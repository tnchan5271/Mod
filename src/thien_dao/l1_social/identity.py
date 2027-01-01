from __future__ import annotations

from dataclasses import asdict
from typing import Any

from ..kernel.constants import AFFILIATIONS
from ..kernel.math import clamp as _clamp
from .models import Character, TanTu


class IdentityMixin:
    def _get_active_character(self, character_id: str) -> Character:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        return character

    def register_disciple(self, master_id: str, disciple_id: str) -> dict[str, Any]:
        master = self.characters.get(master_id)
        if master is None:
            raise KeyError(master_id)
        disciple = self.characters.get(disciple_id)
        if disciple is None:
            raise KeyError(disciple_id)
        if master_id == disciple_id:
            raise ValueError("Master cannot be disciple of themselves")
        if not master.alive or not master.is_active(self.year):
            raise ValueError("Master is not active")
        if not disciple.alive:
            raise ValueError("Disciple is dead")
        if disciple.master_id is not None and disciple.master_id != master_id:
            raise ValueError("Disciple already has a different master")
        if master.lineage_id is None:
            master.lineage_id = master.id
        disciple.master_id = master_id
        disciple.lineage_id = master.lineage_id
        self.record_history(
            "disciple_registered",
            master_id,
            f"{disciple.name} joined lineage of {master.name}",
        )
        return {
            "master_id": master_id,
            "disciple_id": disciple_id,
            "lineage_id": disciple.lineage_id,
        }

    def register_tan_tu(
        self, character_id: str, group_id: str | None = None
    ) -> dict[str, Any]:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        if character.affiliation not in AFFILIATIONS:
            raise ValueError(f"Unknown affiliation: {character.affiliation}")
        if character_id == self.sect.master_id:
            raise ValueError("Sect master cannot become tan tu")
        if character.master_id is not None or character.branch_id is not None:
            raise ValueError("Character must leave sect before becoming tan tu")
        if character.clan_id is not None:
            raise ValueError("Character must leave clan before becoming tan tu")
        group_id = group_id or f"tan_tu_{character_id}"
        group = self.tan_tu.get(group_id)
        if group is None:
            group = TanTu(
                id=group_id,
                name=f"Tán tu {character.name}",
                leader_id=character_id,
            )
            self.tan_tu[group_id] = group
        elif group.leader_id is None:
            group.leader_id = character_id
        character.affiliation = "tan_tu"
        character.tan_tu_id = group_id
        character.role = "tan_tu"
        character.faction_id = group_id
        character.loyalty["tan_tu"] = _clamp(
            character.loyalty.get("tan_tu", 50) + 10
        )
        self.record_history(
            "tan_tu_registered",
            character_id,
            f"{character.name} joined {group.name}",
        )
        return {
            "character_id": character_id,
            "affiliation": character.affiliation,
            "tan_tu_id": group_id,
            "leader_id": group.leader_id,
        }

    def tan_tu_members(self, group_id: str) -> list[str]:
        if group_id not in self.tan_tu:
            raise KeyError(group_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.affiliation == "tan_tu"
            and character.tan_tu_id == group_id
            and character.alive
        )

    def tan_tu_influence(self, group_id: str, issue: str) -> float:
        members = set(self.tan_tu_members(group_id))
        influence = self.influence(issue)
        return round(
            sum(influence.get(member_id, 0.0) for member_id in members), 2
        )

    def patron_contracts(self, character_id: str) -> list[dict[str, Any]]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        return [
            asdict(contract)
            for contract in self.personal_contracts.values()
            if contract.client_id == character_id and contract.status == "active"
        ]

    def patron_influence(self, character_id: str, issue: str) -> float:
        if character_id not in self.characters:
            raise KeyError(character_id)
        patrons = {
            contract.patron_id
            for contract in self.personal_contracts.values()
            if contract.client_id == character_id and contract.status == "active"
        }
        influence = self.influence(issue)
        return round(
            sum(influence.get(patron_id, 0.0) for patron_id in patrons), 2
        )
