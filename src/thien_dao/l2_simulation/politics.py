from __future__ import annotations

from typing import Any

from ..kernel.constants import ISSUE_WEIGHTS
from ..kernel.math import clamp as _clamp
from ..l1_social.models import Character


class PoliticsMixin:
    def _score(self, character: Character, issue: str) -> float:
        weights = ISSUE_WEIGHTS[issue]
        return sum(
            character.power.get(source, 0.0) * weight
            for source, weight in weights.items()
        )

    def influence(
        self, issue: str, include_tan_tu: bool = True
    ) -> dict[str, float]:
        scores = {
            character.id: self._score(character, issue)
            for character in self.characters.values()
            if character.is_active(self.year)
            and (include_tan_tu or character.affiliation != "tan_tu")
        }
        total = sum(scores.values())
        if total <= 0:
            return {}
        ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return {
            character_id: round(score / total * 100, 2)
            for character_id, score in ordered
        }

    def update_politics(self) -> None:
        for character in list(self.characters.values()):
            if not character.is_active(self.year):
                continue
            if character.affiliation == "tan_tu":
                continue
            contract = (
                self.contracts.get(character.branch_id)
                if character.branch_id
                else None
            )
            pressure = 0
            if contract is not None:
                cap = float(self.sect.policies.get("tribute_rate_cap", 1.0))
                effective_rate = min(max(0.0, contract.tribute_rate), cap)
                pressure += int(effective_rate * 40)
                pressure += max(0, int((0.7 - contract.autonomy) * 20))
            memory_pressure = sum(
                memory.weight
                for memory in character.memories
                if memory.kind in {"punishment", "betrayal", "denied_successor"}
            )
            character.grievance = _clamp(
                character.grievance
                + character.ambition // 25
                + pressure
                + min(10, memory_pressure)
                - character.loyalty.get("sect", 50) // 20
            )
            character.satisfaction = _clamp(
                character.satisfaction
                - pressure // 10
                + (character.loyalty.get("sect", 50) - 50) // 10
            )
            if (
                character.lineage_id is not None
                and character.faction_id is None
                and character.grievance >= 50
                and sum(
                    1
                    for member in self.characters.values()
                    if member.lineage_id == character.lineage_id
                    and member.is_active(self.year)
                )
                >= 2
            ):
                character.faction_id = character.lineage_id
                self.record_history(
                    "lineage_activated",
                    character.id,
                    f"{character.name} activated lineage {character.lineage_id}",
                )
            if (
                character.grievance < 70
                or character.ambition < 60
                or character.role not in {"elder", "branch_leader"}
            ):
                continue
            character.faction_id = character.faction_id or f"faction_{character.id}"
            character.power["office"] = character.power.get("office", 0.0) + 5.0
            master = self.characters.get(self.sect.master_id)
            master_is_secluded = master is not None and not master.is_active(self.year)
            regent = (
                self.characters.get(self.sect.regent_id)
                if self.sect.regent_id
                else None
            )
            if master_is_secluded and (
                regent is None
                or self._score(character, "sect_leadership")
                > self._score(regent, "sect_leadership")
            ):
                self.sect.regent_id = character.id
                self.record_history(
                    "regent_changed",
                    character.id,
                    f"{character.name} replaced the regent",
                )
            else:
                self.record_history(
                    "political_challenge",
                    character.id,
                    f"{character.name} challenged the power structure",
                )
            if (
                character.branch_id
                and contract is not None
                and character.loyalty.get("clan", 0) >= 80
                and contract.autonomy < 0.4
            ):
                self.record_history(
                    "secession_risk",
                    character.id,
                    f"{character.name} has a secession risk",
                )
            character.grievance = 30

    def resolve_conflict(
        self, character_id: str, sect_order: str, clan_order: str
    ) -> dict[str, Any]:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        if not sect_order or not clan_order:
            raise ValueError("Conflict orders cannot be empty")
        if character.affiliation == "tan_tu":
            return {
                "decision": "independent",
                "character_id": character_id,
                "choice": "tan_tu",
            }
        if sect_order == clan_order:
            return {
                "decision": "aligned",
                "character_id": character_id,
                "choice": sect_order,
            }
        traits = set(character.traits)
        sect_score = float(character.loyalty.get("sect", 50))
        clan_score = float(character.loyalty.get("clan", 50))
        master_score = float(character.loyalty.get("master", 50))
        if "trung_nghia" in traits:
            sect_score += 15
            master_score += 10
        if "trong_tinh" in traits:
            clan_score += 15
        if "ho_doan" in traits:
            clan_score += 10
        if "tham_quyen" in traits:
            sect_score += 5
            master_score += 10
        memory_multiplier = 0.5 if "vong_ân" in traits else 1.0
        for memory in character.memories:
            if memory.kind in {"punishment", "betrayal", "denied_successor"}:
                sect_score -= memory.weight * 2 * memory_multiplier
                master_score -= memory.weight * 2 * memory_multiplier
            elif memory.kind in {"on_rescue", "on_teaching", "on_mentorship"}:
                sect_score += memory.weight * 2
                master_score += memory.weight * 2
        mediate_score = (
            40
            + character.administration // 2
            + (
                character.loyalty.get("sect", 50)
                + character.loyalty.get("clan", 50)
            )
            // 10
        )
        if "can_trong" in traits:
            mediate_score += 10
        if "hieu_chien" in traits:
            mediate_score -= 10
        defect_score = (
            max(0.0, clan_score - sect_score)
            + character.grievance // 2
            + character.ambition // 4
        )
        if "trung_nghia" in traits:
            defect_score -= 20
        if (
            clan_score >= sect_score + 20
            and character.grievance >= 50
            and master_score < 60
            and defect_score >= 40
        ):
            decision = "defect_clan"
        elif mediate_score >= max(sect_score, clan_score):
            decision = "mediate"
        elif clan_score > sect_score:
            decision = "follow_clan"
        else:
            decision = "follow_sect"
        scores = {
            "sect": round(sect_score, 1),
            "clan": round(clan_score, 1),
            "master": round(master_score, 1),
            "mediate": round(mediate_score, 1),
            "defect": round(defect_score, 1),
        }
        if decision == "follow_sect":
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) + 3
            )
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) - 2
            )
            character.grievance = _clamp(character.grievance + 5)
        elif decision == "follow_clan":
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 3
            )
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) - 2
            )
            character.satisfaction = _clamp(character.satisfaction + 5)
            character.grievance = _clamp(character.grievance + 5)
        elif decision == "mediate":
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) + 1
            )
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 1
            )
            character.grievance = _clamp(character.grievance - 5)
            character.satisfaction = _clamp(character.satisfaction + 3)
        else:
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 5
            )
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) - 10
            )
            character.loyalty["master"] = _clamp(
                character.loyalty.get("master", 50) - 10
            )
            character.faction_id = character.clan_id or f"faction_{character.id}"
            character.grievance = _clamp(character.grievance - 10)
        history_kind = (
            "defected_to_clan" if decision == "defect_clan" else "conflict_resolved"
        )
        self.record_history(
            history_kind,
            character_id,
            f"{decision}: {sect_order} versus {clan_order}",
        )
        return {
            "decision": decision,
            "character_id": character_id,
            "sect_order": sect_order,
            "clan_order": clan_order,
            "scores": scores,
        }
