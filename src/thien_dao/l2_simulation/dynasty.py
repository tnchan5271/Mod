from __future__ import annotations

from typing import Any

from ..kernel.constants import LEGITIMACY_WEIGHTS, SUCCESSOR_RIGHTS
from ..kernel.math import clamp as _clamp
from ..l1_social.models import Character, Clan


class DynastyMixin:
    def _select_clan_heir(self, clan: Clan) -> Character:
        law = self.family_law(clan.id, "succession")
        if law in {"designated", "council"}:
            heir = self.characters.get(clan.heir_id or "")
            if heir is None:
                raise ValueError("No designated clan heir")
            return heir
        candidates = [
            character
            for character in self.characters.values()
            if character.clan_id == clan.id
            and character.is_active(self.year)
            and character.id != clan.leader_id
        ]
        if law == "primogeniture":
            descendants = [
                character
                for character in candidates
                if self._family_path(clan.leader_id, character.id)
            ]
            if descendants:
                candidates = descendants
            elif clan.heir_id:
                candidates = [
                    character
                    for character in candidates
                    if character.id == clan.heir_id
                ]
            if not candidates:
                raise ValueError("Primogeniture requires a clan descendant")
            heir = max(
                candidates,
                key=lambda character: (
                    character.age,
                    self.family_generation(character.id),
                    character.id,
                ),
            )
        elif law == "strongest":
            if not candidates:
                raise ValueError("No eligible clan heir")
            heir = max(
                candidates,
                key=lambda character: (
                    character.combat + character.cultivation,
                    character.id,
                ),
            )
        else:
            raise ValueError(f"Unknown clan succession law: {law}")
        clan.heir_id = heir.id
        return heir

    def succeed_clan(self, clan_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        heir = self._select_clan_heir(clan)
        if not heir.is_active(self.year) or heir.clan_id != clan_id:
            raise ValueError("Clan heir is not active in the clan")
        if heir.id == clan.leader_id:
            raise ValueError("Clan leader is already in power")
        members = [
            character
            for character in self.characters.values()
            if character.clan_id == clan_id
            and character.is_active(self.year)
            and character.id != heir.id
        ]
        support = (
            round(
                sum(character.loyalty.get("clan", 50) for character in members)
                / len(members),
                1,
            )
            if members
            else 100.0
        )
        legitimacy = max(
            self.legitimacy_score(heir.id),
            heir.legitimacy.get("huyet_thong", 0),
            self.bloodline_score(heir.id),
        )
        support_required = (
            60 if self.family_law(clan_id, "succession") == "council" else 50
        )
        completed = (
            legitimacy >= 50
            and clan.stability >= 30
            and support >= support_required
        )
        result = {
            "completed": completed,
            "clan_id": clan_id,
            "heir_id": heir.id,
            "legitimacy": round(legitimacy, 1),
            "clan_support": support,
            "stability": clan.stability,
        }
        if completed:
            previous_leader = self.characters.get(clan.leader_id)
            if previous_leader is not None:
                previous_leader.role = "elder"
            heir.role = "clan_leader"
            clan.leader_id = heir.id
            clan.heir_id = None
            clan.stability = _clamp(clan.stability + 5)
            self.record_history(
                "clan_succession",
                previous_leader.id if previous_leader else heir.id,
                f"{heir.name} succeeded {clan.name}",
            )
            self.record_world_event(
                "clan_succession",
                f"{clan.name} chuyển ngôi cho {heir.name}",
                actor_ids=[heir.id],
                public=True,
            )
        else:
            heir.grievance = _clamp(heir.grievance + 10)
            self.record_history(
                "clan_succession_contested",
                heir.id,
                f"{heir.name} clan succession was contested",
            )
        return result

    def update_clans(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for clan_id in sorted(self.clans):
            clan = self.clans[clan_id]
            members = [
                character
                for character in self.characters.values()
                if character.clan_id == clan_id and character.alive
            ]
            active_marriages = sum(
                1
                for marriage in self.marriages.values()
                if marriage.status == "active"
                and clan_id in {marriage.clan_id, marriage.spouse_clan_id}
            )
            if not members:
                vitality_delta = -4
                stability_delta = -2
            elif clan.treasury < 100:
                vitality_delta = -1
                stability_delta = 0
            else:
                average_loyalty = sum(
                    character.loyalty.get("clan", 50) for character in members
                ) / len(members)
                vitality_delta = 1 + (1 if active_marriages else 0)
                stability_delta = 1 if average_loyalty >= 50 else -1
            clan.vitality = _clamp(clan.vitality + vitality_delta)
            clan.stability = _clamp(clan.stability + stability_delta)
            previous_stage = clan.stage
            if clan.vitality <= 0 or clan.stability <= 0:
                new_stage = "collapsed"
            elif clan.vitality < 30 or clan.stability < 30:
                new_stage = "declining"
            elif clan.vitality >= 80 and clan.stability >= 80:
                new_stage = "prosperous"
            elif (
                previous_stage in {"collapsed", "declining"}
                and clan.vitality >= 50
                and clan.stability >= 50
            ):
                new_stage = "revived"
            elif clan.vitality >= 50 and clan.stability >= 50:
                new_stage = "rising"
            else:
                new_stage = previous_stage
            if new_stage != previous_stage:
                clan.stage = new_stage
                actor_id = clan.leader_id if clan.leader_id in self.characters else "system"
                self.record_history(
                    "clan_lifecycle_changed",
                    actor_id,
                    f"{clan.name}: {previous_stage} -> {new_stage}",
                )
                self.record_world_event(
                    "clan_lifecycle_changed",
                    f"{clan.name}: {previous_stage} -> {new_stage}",
                    actor_ids=[actor_id] if actor_id != "system" else [],
                    public=True,
                )
            result[clan_id] = {
                "stage": clan.stage,
                "vitality": clan.vitality,
                "stability": clan.stability,
                "members": len(members),
                "active_marriages": active_marriages,
                "treasury": clan.treasury,
            }
        return result

    def lineage_members(self, lineage_id: str) -> list[str]:
        return sorted(
            character.id
            for character in self.characters.values()
            if character.lineage_id == lineage_id and character.alive
        )

    def lineage_influence(self, lineage_id: str, issue: str) -> float:
        members = set(self.lineage_members(lineage_id))
        influence = self.influence(issue)
        return round(
            sum(influence.get(member_id, 0.0) for member_id in members), 2
        )

    def legitimacy_score(self, character_id: str) -> float:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        total_weight = sum(LEGITIMACY_WEIGHTS.values())
        score = sum(
            character.legitimacy.get(source, 0) * weight
            for source, weight in LEGITIMACY_WEIGHTS.items()
        ) / total_weight
        if character.master_id and character.lineage_id:
            master = self.characters.get(character.master_id)
            if master is not None and master.lineage_id == character.lineage_id:
                score += 10
        return min(100, score)

    def assign_inheritance(self, heirs: dict[str, str]) -> dict[str, str]:
        if not heirs:
            raise ValueError("Inheritance cannot be empty")
        unknown = set(heirs) - set(SUCCESSOR_RIGHTS)
        if unknown:
            raise ValueError(f"Unknown successor rights: {sorted(unknown)}")
        for heir_id in heirs.values():
            heir = self.characters.get(heir_id)
            if heir is None:
                raise KeyError(heir_id)
            if not heir.alive:
                raise ValueError("Dead characters cannot inherit")
        self.sect.inheritance.update(heirs)
        self.record_history(
            "inheritance_assigned",
            self.sect.master_id,
            f"{len(heirs)} inheritance rights assigned",
        )
        return dict(self.sect.inheritance)

    def succeed(self, heir_id: str) -> dict[str, Any]:
        heir = self.characters.get(heir_id)
        if heir is None:
            raise KeyError(heir_id)
        if not heir.alive:
            raise ValueError("Dead characters cannot succeed")
        if not heir.is_active(self.year):
            raise ValueError("Heir is not active")
        if heir.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot succeed to sect leadership")
        if heir_id == self.sect.master_id:
            raise ValueError("Heir is already master")
        legitimacy = self.legitimacy_score(heir_id)
        voters = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.id != heir_id
            and character.affiliation != "tan_tu"
            and character.role in {"elder", "branch_leader"}
        ]
        votes: dict[str, str] = {}
        support_weight = 0.0
        total_weight = 0.0
        for voter in sorted(voters, key=lambda character: character.id):
            weight = max(1.0, self._score(voter, "sect_leadership") / 10)
            score = (
                30
                + legitimacy * 0.5
                + voter.loyalty.get("sect", 50) * 0.2
                + heir.legitimacy.get("truong_lao", 0) * 0.2
            )
            vote = "support" if score >= 60 else "oppose"
            votes[voter.id] = vote
            total_weight += weight
            if vote == "support":
                support_weight += weight
        support = (
            round(support_weight / total_weight * 100, 1)
            if total_weight
            else 0.0
        )
        completed = legitimacy >= 50 and support >= 50
        result = {
            "completed": completed,
            "heir_id": heir_id,
            "legitimacy": round(legitimacy, 1),
            "council_support": support,
            "votes": votes,
        }
        if completed:
            previous_master = self.sect.master_id
            previous_character = self.characters.get(previous_master)
            if previous_character is not None:
                previous_character.role = "elder"
            heir.role = "master"
            self.sect.master_id = heir_id
            self.sect.regent_id = None
            self.sect.inheritance["chinh_quyen"] = heir_id
            self.record_history(
                "succession",
                previous_master,
                f"{heir.name} succeeded with legitimacy={result['legitimacy']}",
            )
        else:
            heir.grievance = _clamp(heir.grievance + 10)
            self.record_history(
                "succession_contested",
                heir_id,
                f"{heir.name} succession was contested",
            )
        return result
