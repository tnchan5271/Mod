from __future__ import annotations

from copy import deepcopy
from typing import Any

from .models import Character, Clan


class OwnershipMixin:
    def transact(self, amount: int, description: str, actor_id: str = "system") -> None:
        new_balance = self.sect.treasury + amount
        if new_balance < 0:
            raise ValueError("Insufficient sect treasury")
        self.sect.treasury = new_balance
        self.sect.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": self.sect.treasury,
                "description": description,
            }
        )

    def transact_clan(
        self,
        clan_id: str,
        amount: int,
        description: str,
        actor_id: str = "system",
    ) -> None:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        new_balance = clan.treasury + amount
        if new_balance < 0:
            raise ValueError("Insufficient clan treasury")
        clan.treasury = new_balance
        clan.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": clan.treasury,
                "description": description,
            }
        )

    def _transfer_clan_assets(
        self,
        clan: Clan,
        character: Character,
        amount: int,
        items: dict[str, int],
    ) -> None:
        if amount < 0 or clan.treasury < amount:
            raise ValueError("Insufficient clan treasury")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count < 0
                or clan.inventory.get(item, 0) < count
            ):
                raise ValueError(f"Invalid clan inventory transfer: {item}")
        clan.treasury -= amount
        character.inventory["linh_thach"] = (
            character.inventory.get("linh_thach", 0) + amount
        )
        clan.ledger.append(
            {
                "year": self.year,
                "actor_id": character.id,
                "amount": -amount,
                "balance": clan.treasury,
                "description": f"Inheritance to {character.name}",
            }
        )
        for item, count in items.items():
            if count == 0:
                continue
            clan.inventory[item] -= count
            if clan.inventory[item] == 0:
                del clan.inventory[item]
            character.inventory[item] = (
                character.inventory.get(item, 0) + count
            )

    def distribute_clan_estate(
        self, clan_id: str, recipient_id: str | None = None
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        law = self.family_law(clan_id, "inheritance")
        if law == "equal":
            if recipient_id is not None:
                raise ValueError("Equal inheritance chooses recipients automatically")
            recipients = [
                character
                for character in self.characters.values()
                if character.clan_id == clan_id and character.is_active(self.year)
            ]
            if not recipients:
                raise ValueError("No active clan members to inherit")
            treasury_share = clan.treasury // len(recipients)
            item_shares = {
                item: count // len(recipients)
                for item, count in clan.inventory.items()
            }
            for recipient in recipients:
                self._transfer_clan_assets(
                    clan, recipient, treasury_share, item_shares
                )
            self.record_history(
                "clan_estate_distributed",
                clan.leader_id,
                f"{clan.name} distributed estate equally",
            )
            return {
                "law": law,
                "recipients": [character.id for character in recipients],
                "remaining_treasury": clan.treasury,
                "remaining_inventory": deepcopy(clan.inventory),
            }
        recipient = self.characters.get(recipient_id or clan.heir_id or "")
        if recipient is None and law == "leader":
            recipient = self.characters.get(clan.leader_id)
        if recipient is None:
            raise ValueError("No eligible estate recipient")
        if not recipient.is_active(self.year) or recipient.clan_id != clan_id:
            raise ValueError("Estate recipient must be an active clan member")
        if law == "leader" and recipient.id != clan.leader_id:
            raise ValueError("Leader law requires the current clan leader")
        if law == "primogeniture" and not (
            recipient.id == clan.heir_id
            or self._family_path(clan.leader_id, recipient.id)
        ):
            raise ValueError("Primogeniture requires a descendant or designated heir")
        items = deepcopy(clan.inventory)
        amount = clan.treasury
        self._transfer_clan_assets(clan, recipient, amount, items)
        self.record_history(
            "clan_estate_distributed",
            recipient.id,
            f"{clan.name} transferred estate to {recipient.name}",
        )
        return {
            "law": law,
            "recipient_id": recipient.id,
            "treasury_transferred": amount,
            "items_transferred": items,
            "remaining_treasury": clan.treasury,
        }

    def _army_owner(self, owner_type: str, owner_id: str) -> Any:
        if owner_type == "sect":
            if owner_id != self.sect.id:
                raise KeyError(owner_id)
            return self.sect
        if owner_type == "branch":
            owner = self.branches.get(owner_id)
        elif owner_type == "clan":
            owner = self.clans.get(owner_id)
        elif owner_type == "character":
            owner = self.characters.get(owner_id)
        else:
            raise ValueError(f"Unknown army owner type: {owner_type}")
        if owner is None:
            raise KeyError(owner_id)
        return owner

    def _owner_leader_id(self, owner_type: str, owner_id: str) -> str:
        owner = self._army_owner(owner_type, owner_id)
        if owner_type == "sect":
            return owner.master_id
        if owner_type == "character":
            return owner.id
        return owner.leader_id

    def _change_owner_treasury(
        self,
        owner_type: str,
        owner_id: str,
        amount: int,
        description: str,
        actor_id: str,
    ) -> int:
        owner = self._army_owner(owner_type, owner_id)
        if owner_type == "character":
            balance = owner.inventory.get("linh_thach", 0) + amount
            if balance < 0:
                raise ValueError("Insufficient character treasury")
            owner.inventory["linh_thach"] = balance
            return balance
        balance = owner.treasury + amount
        if balance < 0:
            raise ValueError("Insufficient owner treasury")
        owner.treasury = balance
        owner.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": balance,
                "description": description,
            }
        )
        return balance

    def _owner_inventory(self, owner_type: str, owner_id: str) -> dict[str, int]:
        if owner_type == "sect":
            if owner_id != self.sect.id:
                raise KeyError(owner_id)
            return self.sect.inventory
        if owner_type == "branch":
            branch = self.branches.get(owner_id)
            if branch is None:
                raise KeyError(owner_id)
            return branch.inventory
        if owner_type == "clan":
            clan = self.clans.get(owner_id)
            if clan is None:
                raise KeyError(owner_id)
            return clan.inventory
        if owner_type == "character":
            character = self.characters.get(owner_id)
            if character is None:
                raise KeyError(owner_id)
            return character.inventory
        raise ValueError(f"Unknown owner type: {owner_type}")
