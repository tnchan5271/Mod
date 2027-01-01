from __future__ import annotations

from typing import Any

from ..kernel.math import clamp as _clamp


class DiplomacyMixin:
    def send_gift(self, faction_id: str, amount: int) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("Gift amount must be a positive integer")
        if self.sect.treasury < amount:
            raise ValueError("Insufficient sect treasury")
        self.transact(-amount, f"Gift to {faction.name}", self.sect.master_id)
        faction.treasury += amount
        faction.ledger.append(
            {
                "year": self.year,
                "actor_id": self.sect.master_id,
                "amount": amount,
                "balance": faction.treasury,
                "description": f"Gift from {self.sect.name}",
            }
        )
        faction.attitude = _clamp(faction.attitude + max(1, amount // 10))
        self.record_history(
            "diplomatic_gift",
            self.sect.master_id,
            f"Gift sent to {faction.name}",
        )
        return {
            "faction_id": faction_id,
            "amount": amount,
            "attitude": faction.attitude,
        }

    def sign_peace(self, war_id: str) -> dict[str, Any]:
        if war_id not in self.wars:
            raise KeyError(war_id)
        war = self.wars[war_id]
        if war.status != "active":
            raise ValueError("War is not active")
        faction = self.factions.get(war.defender_id)
        if faction is None:
            raise KeyError(war.defender_id)
        accepted = faction.attitude >= 20
        if accepted:
            war.status = "peace"
            self.record_history(
                "war_peace",
                self.sect.master_id,
                f"Peace signed with {faction.name}",
            )
        else:
            self.record_history(
                "peace_rejected",
                self.sect.master_id,
                f"Peace rejected by {faction.name}",
            )
        return {
            "accepted": accepted,
            "war_id": war_id,
            "attitude": faction.attitude,
            "status": war.status,
        }

    def form_alliance(self, faction_id: str) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if faction.allied:
            return {
                "accepted": True,
                "faction_id": faction_id,
                "attitude": faction.attitude,
                "allied": True,
            }
        active_war = any(
            war.defender_id == faction_id and war.status == "active"
            for war in self.wars.values()
        )
        accepted = faction.attitude >= 50 and not active_war
        if accepted:
            faction.allied = True
            self.record_history(
                "alliance_formed",
                self.sect.master_id,
                f"Alliance formed with {faction.name}",
            )
        else:
            self.record_history(
                "alliance_rejected",
                self.sect.master_id,
                f"Alliance rejected by {faction.name}",
            )
        return {
            "accepted": accepted,
            "faction_id": faction_id,
            "attitude": faction.attitude,
            "allied": faction.allied,
        }
