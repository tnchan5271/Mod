from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from typing import Any

from ..kernel.constants import FAMILY_LAW_DEFAULTS, FAMILY_LAW_VALUES
from ..kernel.math import clamp as _clamp
from .models import Character, FamilyLink


class RelationshipMixin:
    def clan_members(self, clan_id: str) -> list[str]:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.clan_id == clan_id and character.alive
        )

    def _leave_tan_tu_group(self, character: Character) -> None:
        group_id = character.tan_tu_id
        if group_id is None:
            if character.affiliation == "tan_tu":
                character.faction_id = None
            return
        character.tan_tu_id = None
        if character.faction_id == group_id:
            character.faction_id = None
        group = self.tan_tu.get(group_id)
        if group is None or group.leader_id != character.id:
            return
        remaining = sorted(
            candidate.id
            for candidate in self.characters.values()
            if candidate.id != character.id
            and candidate.affiliation == "tan_tu"
            and candidate.tan_tu_id == group_id
            and candidate.is_active(self.year)
        )
        group.leader_id = remaining[0] if remaining else None

    def register_clan_member(self, character_id: str, clan_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.is_active(self.year):
            raise ValueError("Only active characters can join a clan")
        if character.clan_id not in {None, clan_id}:
            raise ValueError("Character already belongs to another clan")
        was_tan_tu = character.affiliation == "tan_tu" or character.tan_tu_id is not None
        already_member = character.clan_id == clan_id
        if was_tan_tu:
            self._leave_tan_tu_group(character)
        character.clan_id = clan_id
        if was_tan_tu:
            character.affiliation = "clan"
            character.faction_id = clan_id
            character.role = (
                "clan_leader" if clan.leader_id == character_id else "clan_member"
            )
        character.loyalty.setdefault("clan", 50)
        if not already_member:
            self.record_history(
                "clan_member_registered",
                character_id,
                f"{character.name} joined {clan.name}",
            )
        return {
            "character_id": character_id,
            "clan_id": clan_id,
            "affiliation": character.affiliation,
            "tan_tu_id": character.tan_tu_id,
            "faction_id": character.faction_id,
        }

    def designate_clan_heir(self, clan_id: str, character_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Clan heir must be active")
        if character.clan_id != clan_id:
            raise ValueError("Clan heir must belong to the clan")
        if character_id == clan.leader_id:
            raise ValueError("Clan leader cannot be their own heir")
        clan.heir_id = character_id
        self.record_history(
            "clan_heir_designated",
            clan.leader_id,
            f"{character.name} designated as heir of {clan.name}",
        )
        return {
            "clan_id": clan_id,
            "heir_id": character_id,
            "legitimacy": round(
                max(
                    self.legitimacy_score(character_id),
                    character.legitimacy.get("huyet_thong", 0),
                    self.bloodline_score(character_id),
                ),
                1,
            ),
        }

    def _family_path(
        self,
        start_id: str,
        target_id: str,
        clan_id: str | None = None,
        seen: set[str] | None = None,
    ) -> bool:
        if start_id == target_id:
            return True
        visited = set(seen or [])
        if start_id in visited:
            return False
        visited.add(start_id)
        for link in self.family_links.values():
            if not link.active or link.parent_id != start_id:
                continue
            if clan_id is not None and link.clan_id != clan_id:
                continue
            if self._family_path(link.child_id, target_id, clan_id, visited):
                return True
        return False

    def record_parent_child(
        self,
        clan_id: str,
        parent_id: str,
        child_id: str,
        kind: str = "blood",
    ) -> FamilyLink:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        parent = self.characters.get(parent_id)
        child = self.characters.get(child_id)
        if parent is None:
            raise KeyError(parent_id)
        if child is None:
            raise KeyError(child_id)
        if parent_id == child_id:
            raise ValueError("A character cannot be their own parent")
        if child.clan_id != clan_id:
            raise ValueError("Child must belong to the stated clan")
        if kind not in {"blood", "adopted"}:
            raise ValueError("Family link kind must be blood or adopted")
        if self._family_path(child_id, parent_id):
            raise ValueError("Family link would create a cycle")
        for link in self.family_links.values():
            if (
                link.active
                and link.clan_id == clan_id
                and link.parent_id == parent_id
                and link.child_id == child_id
                and link.kind == kind
            ):
                raise ValueError("Family link already exists")
        link = FamilyLink(
            id=f"family_link_{len(self.family_links)}",
            clan_id=clan_id,
            parent_id=parent_id,
            child_id=child_id,
            kind=kind,
            year=self.year,
        )
        self.family_links[link.id] = link
        self.record_history(
            "family_link_created",
            child_id,
            f"{parent.name} -> {child.name} ({kind})",
        )
        return link

    def family_ancestors(self, character_id: str) -> list[str]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        found: set[str] = set()
        pending = [character_id]
        while pending:
            current = pending.pop(0)
            for link in self.family_links.values():
                if not link.active or link.child_id != current:
                    continue
                parent_id = link.parent_id
                if parent_id == character_id or parent_id in found:
                    continue
                found.add(parent_id)
                pending.append(parent_id)
        return sorted(found)

    def family_descendants(self, character_id: str) -> list[str]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        found: set[str] = set()
        pending = [character_id]
        while pending:
            current = pending.pop(0)
            for link in self.family_links.values():
                if not link.active or link.parent_id != current:
                    continue
                child_id = link.child_id
                if child_id == character_id or child_id in found:
                    continue
                found.add(child_id)
                pending.append(child_id)
        return sorted(found)

    def family_generation(self, character_id: str) -> int:
        if character_id not in self.characters:
            raise KeyError(character_id)
        memo: dict[str, int] = {}

        def visit(current_id: str, visiting: set[str]) -> int:
            if current_id in memo:
                return memo[current_id]
            if current_id in visiting:
                raise ValueError("Family tree contains a cycle")
            parents = [
                link.parent_id
                for link in self.family_links.values()
                if link.active and link.child_id == current_id
            ]
            if not parents:
                memo[current_id] = 0
                return 0
            next_visiting = visiting | {current_id}
            value = 1 + max(visit(parent_id, next_visiting) for parent_id in parents)
            memo[current_id] = value
            return value

        return visit(character_id, set())

    def bloodline_traits(self, character_id: str) -> dict[str, int]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        memo: dict[str, dict[str, int]] = {}

        def visit(current_id: str, visiting: set[str]) -> dict[str, int]:
            if current_id in memo:
                return deepcopy(memo[current_id])
            if current_id in visiting:
                raise ValueError("Family tree contains a cycle")
            character = self.characters.get(current_id)
            if character is None:
                return {}
            traits = {
                str(trait): max(0, int(value))
                for trait, value in character.bloodline.items()
            }
            next_visiting = visiting | {current_id}
            for link in self.family_links.values():
                if (
                    not link.active
                    or link.kind != "blood"
                    or link.child_id != current_id
                ):
                    continue
                for trait, value in visit(link.parent_id, next_visiting).items():
                    inherited = value // 2
                    if inherited:
                        traits[trait] = min(
                            100, traits.get(trait, 0) + inherited
                        )
            memo[current_id] = traits
            return deepcopy(traits)

        return visit(character_id, set())

    def bloodline_score(self, character_id: str) -> int:
        return min(100, sum(self.bloodline_traits(character_id).values()))

    def family_tree(self, clan_id: str) -> dict[str, Any]:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        related = {
            character.id
            for character in self.characters.values()
            if character.clan_id == clan_id
        }
        links = [
            link for link in self.family_links.values() if link.clan_id == clan_id
        ]
        for link in links:
            related.update({link.parent_id, link.child_id})
        return {
            "clan_id": clan_id,
            "characters": sorted(related),
            "generations": {
                character_id: self.family_generation(character_id)
                for character_id in sorted(related)
            },
            "bloodlines": {
                character_id: self.bloodline_traits(character_id)
                for character_id in sorted(related)
            },
            "links": [asdict(link) for link in links],
        }

    def are_relatives(self, first_id: str, second_id: str) -> bool:
        if first_id not in self.characters:
            raise KeyError(first_id)
        if second_id not in self.characters:
            raise KeyError(second_id)
        if first_id == second_id:
            return True
        if first_id in self.family_ancestors(second_id):
            return True
        if second_id in self.family_ancestors(first_id):
            return True
        first_parents = {
            link.parent_id
            for link in self.family_links.values()
            if link.active and link.child_id == first_id
        }
        second_parents = {
            link.parent_id
            for link in self.family_links.values()
            if link.active and link.child_id == second_id
        }
        return bool(first_parents & second_parents)

    def set_family_law(
        self,
        clan_id: str,
        kind: str,
        value: str,
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        if kind not in FAMILY_LAW_VALUES:
            raise ValueError(f"Unknown family law: {kind}")
        if value not in FAMILY_LAW_VALUES[kind]:
            raise ValueError(f"Invalid value for family law {kind}: {value}")
        actor = self.characters.get(actor_id or clan.leader_id)
        if actor is None:
            raise KeyError(actor_id or clan.leader_id)
        if not actor.is_active(self.year) or actor.id != clan.leader_id:
            raise ValueError("Only the active clan leader can change family law")
        clan.family_laws[kind] = value
        self.record_history(
            "family_law_changed",
            actor.id,
            f"{clan.name} {kind}={value}",
        )
        self.record_world_event(
            "family_law_changed",
            f"{clan.name} đổi gia pháp {kind}: {value}",
            actor_ids=[actor.id],
            public=False,
        )
        return {"clan_id": clan_id, "kind": kind, "value": value}

    def family_law(self, clan_id: str, kind: str) -> str:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        if kind not in FAMILY_LAW_DEFAULTS:
            raise ValueError(f"Unknown family law: {kind}")
        return str(clan.family_laws.get(kind, FAMILY_LAW_DEFAULTS[kind]))

    def judge_clan_member(
        self,
        clan_id: str,
        character_id: str,
        decision: str,
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        target = self.characters.get(character_id)
        if target is None:
            raise KeyError(character_id)
        if target.clan_id != clan_id:
            raise ValueError("Target must belong to the clan")
        if decision not in {"punish", "pardon"}:
            raise ValueError("Decision must be punish or pardon")
        law = self.family_law(clan_id, "discipline")
        if law == "pardon" and decision != "pardon":
            raise ValueError("Clan law requires pardon")
        actor = self.characters.get(actor_id or clan.leader_id)
        if actor is None or not actor.is_active(self.year):
            raise ValueError("Judging authority is not active")
        if law == "sect":
            if actor.id != self.sect.master_id:
                raise ValueError("Sect law requires the sect master")
        elif actor.id != clan.leader_id:
            raise ValueError("Only the clan leader can judge this member")
        if decision == "punish":
            target.grievance = _clamp(target.grievance + 20)
            target.loyalty["clan"] = _clamp(target.loyalty.get("clan", 50) - 10)
        else:
            target.grievance = max(0, target.grievance - 20)
        self.record_history(
            "clan_discipline",
            actor.id,
            f"{target.name} {decision} under {law} law",
        )
        return {
            "clan_id": clan_id,
            "character_id": character_id,
            "decision": decision,
            "grievance": target.grievance,
        }
