from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.math import clamp as _clamp
from ..l1_social.models import Character, VassalContract
from .constants import ARMY_OWNER_TYPES, WAR_OBJECTIVES
from .models import Army, MercenaryContract, War


class MilitaryMixin:
    def declare_war(
        self, faction_id: str, objective: str = "territory"
    ) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if objective not in WAR_OBJECTIVES:
            raise ValueError(f"Unknown war objective: {objective}")
        if faction.allied:
            raise ValueError("Cannot declare war on an ally")
        if any(
            war.defender_id == faction_id and war.status == "active"
            for war in self.wars.values()
        ):
            raise ValueError("War is already active")
        war = War(
            id=f"war_{faction_id}_{len(self.wars)}",
            attacker_id=self.sect.id,
            defender_id=faction_id,
            objective=objective,
        )
        self.wars[war.id] = war
        self.record_history(
            "war_declared",
            self.sect.master_id,
            f"{self.sect.name} declared war on {faction.name}",
        )
        return {
            "war_id": war.id,
            "status": war.status,
            "objective": war.objective,
        }

    def _war_supplier_inventory(self, supplier: Character) -> dict[str, int]:
        if supplier.branch_id:
            branch = self.branches.get(supplier.branch_id)
            if branch is not None and branch.leader_id == supplier.id:
                return branch.inventory
        return supplier.inventory

    def send_war_supplies(
        self, war_id: str, supplier_id: str, items: dict[str, int]
    ) -> dict[str, Any]:
        war = self.wars.get(war_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        supplier = self._get_active_character(supplier_id)
        if not isinstance(items, dict) or not items:
            raise ValueError("War supplies cannot be empty")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
            ):
                raise ValueError("Invalid war supply item")
        inventory = self._war_supplier_inventory(supplier)
        for item, count in items.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            inventory[item] -= count
            war.supplies[item] = war.supplies.get(item, 0) + count
        self.record_history(
            "war_supplies_sent",
            supplier_id,
            f"{supplier.name} sent supplies to {war.id}",
        )
        return {"war_id": war_id, "supplies": deepcopy(war.supplies)}

    def update_war_logistics(self) -> None:
        for war in self.wars.values():
            if war.status != "active":
                continue
            consumed = False
            for item in ("pill", "herb", "food"):
                if war.supplies.get(item, 0) > 0:
                    war.supplies[item] -= 1
                    if war.supplies[item] == 0:
                        del war.supplies[item]
                    consumed = True
                    break
            if consumed:
                war.supply_shortage = max(0, war.supply_shortage - 1)
            else:
                war.supply_shortage += 1
            if war.supply_shortage == 3:
                self.record_history(
                    "war_supply_crisis",
                    self.sect.master_id,
                    f"War {war.id} has a supply crisis",
                )
                self.record_world_event(
                    "war_supply_crisis",
                    f"War {war.id} has a supply crisis",
                    actor_ids=[war.attacker_id, war.defender_id],
                    public=True,
                )

    def hire_mercenary(
        self, war_id: str, mercenary_id: str, fee: int
    ) -> MercenaryContract:
        war = self.wars.get(war_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        mercenary = self._get_active_character(mercenary_id)
        if mercenary.affiliation != "tan_tu":
            raise ValueError("Only tan tu can sign a mercenary contract")
        if mercenary_id in war.mercenary_ids:
            raise ValueError("Mercenary is already hired")
        if not isinstance(fee, int) or isinstance(fee, bool) or fee <= 0:
            raise ValueError("Mercenary fee must be a positive integer")
        if any(
            contract.war_id == war_id
            and contract.mercenary_id == mercenary_id
            and contract.status == "offered"
            for contract in self.mercenary_contracts.values()
        ):
            raise ValueError("Mercenary contract is already pending")
        contract = MercenaryContract(
            id=f"mercenary_{len(self.mercenary_contracts)}",
            war_id=war_id,
            mercenary_id=mercenary_id,
            fee=fee,
        )
        self.mercenary_contracts[contract.id] = contract
        self.record_history(
            "mercenary_offered",
            self.sect.master_id,
            f"Offered {mercenary.name} a mercenary contract",
        )
        return contract

    def respond_mercenary_contract(
        self, contract_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        contract = self.mercenary_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if character_id != contract.mercenary_id:
            raise ValueError("Only the mercenary can respond")
        if contract.status != "offered":
            raise ValueError("Mercenary contract is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        mercenary = self._get_active_character(character_id)
        war = self.wars.get(contract.war_id)
        if war is None:
            raise KeyError(contract.war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        fee_paid = 0
        if decision == "accept":
            if mercenary.id in war.mercenary_ids:
                raise ValueError("Mercenary is already hired")
            if self.sect.treasury < contract.fee:
                raise ValueError("Insufficient sect treasury")
            self.transact(
                -contract.fee, f"Mercenary {mercenary.name}", mercenary.id
            )
            war.mercenary_ids.append(mercenary.id)
            contract.status = "active"
            fee_paid = contract.fee
        else:
            contract.status = "declined"
        self.record_history(
            f"mercenary_{contract.status}",
            mercenary.id,
            f"{mercenary.name} {decision} mercenary contract",
        )
        return {
            "status": contract.status,
            "war_id": war.id,
            "fee_paid": fee_paid,
        }

    def _validate_army_items(
        self, items: dict[str, int], allow_zero: bool = False
    ) -> None:
        if not isinstance(items, dict):
            raise ValueError("Army items must be a dictionary")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count < 0
                or (count == 0 and not allow_zero)
            ):
                raise ValueError(f"Invalid army item: {item}")

    def create_army(
        self,
        owner_type: str,
        owner_id: str,
        name: str,
        commander_id: str,
        troops: int = 0,
        equipment: dict[str, int] | None = None,
        supplies: dict[str, int] | None = None,
    ) -> Army:
        if owner_type not in ARMY_OWNER_TYPES:
            raise ValueError(f"Unknown army owner type: {owner_type}")
        self._army_owner(owner_type, owner_id)
        if not isinstance(name, str) or not name:
            raise ValueError("Army name cannot be empty")
        commander = self.characters.get(commander_id)
        if commander is None or not commander.is_active(self.year):
            raise ValueError("Army commander must be active")
        leader_id = self._owner_leader_id(owner_type, owner_id)
        if owner_type in {"branch", "clan", "character"} and commander_id != leader_id:
            raise ValueError("Commander must lead the army owner")
        if owner_type == "sect" and commander.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot command a sect army")
        if not isinstance(troops, int) or isinstance(troops, bool) or troops < 0:
            raise ValueError("Army troops must be a non-negative integer")
        equipment = deepcopy(equipment or {})
        supplies = deepcopy(supplies or {})
        self._validate_army_items(equipment, allow_zero=True)
        self._validate_army_items(supplies, allow_zero=True)
        if "troops" in equipment or "troops" in supplies:
            raise ValueError("Troops must use the dedicated troops argument")
        inventory = self._owner_inventory(owner_type, owner_id)
        required = {"troops": troops}
        for item, count in [*equipment.items(), *supplies.items()]:
            required[item] = required.get(item, 0) + count
        for item, count in required.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item} in owner inventory")
        for item, count in required.items():
            if count == 0:
                continue
            inventory[item] -= count
            if inventory[item] == 0:
                del inventory[item]
        army = Army(
            id=f"army_{len(self.armies)}",
            name=name,
            owner_type=owner_type,
            owner_id=owner_id,
            commander_id=commander_id,
            troop_count=troops,
            equipment=equipment,
            supplies=supplies,
            created_year=self.year,
        )
        self.armies[army.id] = army
        self.record_history(
            "army_created", commander_id, f"{commander.name} created {name}"
        )
        return army

    def recruit_troops(self, army_id: str, count: int, cost: int) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
            raise ValueError("Recruit count must be a positive integer")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost <= 0:
            raise ValueError("Recruitment cost must be a positive integer")
        actor_id = self._owner_leader_id(army.owner_type, army.owner_id)
        actor = self.characters.get(actor_id)
        if actor is None or not actor.is_active(self.year):
            raise ValueError("Army owner leader must be active")
        self._change_owner_treasury(
            army.owner_type,
            army.owner_id,
            -cost,
            f"Recruit troops for {army.name}",
            actor_id,
        )
        army.troop_count += count
        self.record_history(
            "troops_recruited", actor_id, f"{army.name} recruited {count} troops"
        )
        return {"army_id": army_id, "troop_count": army.troop_count, "cost": cost}

    def send_army_supplies(
        self, army_id: str, items: dict[str, int]
    ) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        self._validate_army_items(items)
        if not items:
            raise ValueError("Army supplies cannot be empty")
        inventory = self._owner_inventory(army.owner_type, army.owner_id)
        for item, count in items.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            inventory[item] -= count
            if inventory[item] == 0:
                del inventory[item]
            army.supplies[item] = army.supplies.get(item, 0) + count
        self.record_history(
            "army_supplies_sent",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} received supplies",
        )
        return {"army_id": army_id, "supplies": deepcopy(army.supplies)}

    def update_armies(self) -> dict[str, dict[str, Any]]:
        report: dict[str, dict[str, Any]] = {}
        for army_id in sorted(self.armies):
            army = self.armies[army_id]
            if army.status != "active":
                continue
            required_food = max(1, army.troop_count // 100) if army.troop_count else 0
            if required_food and army.supplies.get("food", 0) >= required_food:
                army.supplies["food"] -= required_food
                if army.supplies["food"] == 0:
                    del army.supplies["food"]
                army.supply_shortage = max(0, army.supply_shortage - 1)
                army.morale = _clamp(army.morale + 1)
            elif required_food:
                army.supply_shortage += 1
                army.morale = _clamp(army.morale - 5)
                if army.supply_shortage == 3:
                    self.record_history(
                        "army_supply_crisis",
                        army.commander_id,
                        f"{army.name} has a supply crisis",
                    )
            else:
                army.morale = _clamp(army.morale + 1)
            commander = self.characters.get(army.commander_id)
            if commander is None or not commander.is_active(self.year):
                army.morale = _clamp(army.morale - 3)
            report[army_id] = {
                "troop_count": army.troop_count,
                "morale": army.morale,
                "supply_shortage": army.supply_shortage,
                "supplies": deepcopy(army.supplies),
            }
        return report

    def disband_army(self, army_id: str) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        inventory = self._owner_inventory(army.owner_type, army.owner_id)
        returned = {"troops": army.troop_count}
        for item, count in [*army.equipment.items(), *army.supplies.items()]:
            returned[item] = returned.get(item, 0) + count
        for item, count in returned.items():
            inventory[item] = inventory.get(item, 0) + count
        army.troop_count = 0
        army.equipment = {}
        army.supplies = {}
        army.status = "disbanded"
        self.record_history(
            "army_disbanded",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} disbanded and returned assets",
        )
        return {"army_id": army_id, "returned": returned}

    def assign_army_to_war(self, army_id: str, war_id: str) -> dict[str, Any]:
        army = self.armies.get(army_id)
        war = self.wars.get(war_id)
        if army is None:
            raise KeyError(army_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active" or army.status != "active":
            raise ValueError("War and army must be active")
        if war.attacker_id != self.sect.id or army.owner_type != "sect":
            raise ValueError("Only sect armies can join this war")
        if army_id in war.army_ids:
            raise ValueError("Army is already assigned to war")
        war.army_ids.append(army_id)
        self.record_history(
            "army_assigned_to_war",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} joined {war.id}",
        )
        return {"war_id": war_id, "army_id": army_id}

    def army_power(self, army_id: str) -> float:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active" or army.troop_count <= 0:
            return 0.0
        commander = self.characters.get(army.commander_id)
        command = (
            commander.combat // 10
            if commander is not None and commander.is_active(self.year)
            else 0
        )
        base = (
            army.troop_count
            + sum(army.equipment.values())
            + command
            + army.veterans * 2
        )
        supply_factor = max(0.25, 1.0 - army.supply_shortage * 0.2)
        return round(base * (army.morale / 100) * supply_factor, 1)

    def _apply_army_losses(self, army_ids: list[str], losses: int) -> None:
        for army_id in army_ids:
            army = self.armies.get(army_id)
            if army is None or army.status != "active" or army.troop_count <= 0:
                continue
            troop_loss = min(army.troop_count, max(1, losses // 10))
            army.troop_count -= troop_loss
            army.veterans = max(0, army.veterans - 1)
            army.morale = _clamp(army.morale - 5)

    def _vassal_power(self, contract: VassalContract) -> float:
        if contract.status != "active":
            return 0.0
        if contract.vassal_type == "faction":
            faction = self.factions.get(contract.vassal_id)
            if faction is None:
                return 0.0
            return float(faction.military + faction.territory_defense // 2)
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        leader = self.characters.get(leader_id)
        if leader is None or not leader.is_active(self.year):
            return 0.0
        leader_power = max(0, leader.power.get("military", 0)) // 2
        army_power = sum(
            self.army_power(army.id)
            for army in self.armies.values()
            if army.status == "active"
            and army.owner_type == contract.vassal_type
            and army.owner_id == contract.vassal_id
        )
        return float(leader_power + army_power)

    def vassal_military(self, patron_id: str | None = None) -> float:
        patron_id = patron_id or self.sect.id
        return round(
            sum(
                self._vassal_power(contract)
                for contract in self.vassal_contracts.values()
                if contract.patron_id == patron_id and contract.status == "active"
            ),
            1,
        )

    def _vassal_balance(self, contract: VassalContract) -> int:
        if contract.vassal_type == "faction":
            faction = self.factions.get(contract.vassal_id)
            if faction is None:
                raise KeyError(contract.vassal_id)
            return faction.treasury
        if contract.vassal_type == "character":
            character = self.characters.get(contract.vassal_id)
            if character is None:
                raise KeyError(contract.vassal_id)
            return character.inventory.get("linh_thach", 0)
        owner = self._army_owner(contract.vassal_type, contract.vassal_id)
        return owner.treasury

    def _spend_vassal(
        self, contract: VassalContract, amount: int, description: str
    ) -> None:
        if amount <= 0:
            return
        if self._vassal_balance(contract) < amount:
            raise ValueError("Insufficient vassal treasury")
        if contract.vassal_type in {"branch", "clan"}:
            self._change_owner_treasury(
                contract.vassal_type,
                contract.vassal_id,
                -amount,
                description,
                self.sect.master_id,
            )
        elif contract.vassal_type == "character":
            character = self.characters[contract.vassal_id]
            character.inventory["linh_thach"] -= amount
        else:
            self.factions[contract.vassal_id].treasury -= amount

    def update_vassals(self) -> dict[str, dict[str, Any]]:
        report: dict[str, dict[str, Any]] = {}
        for contract_id in sorted(self.vassal_contracts):
            contract = self.vassal_contracts[contract_id]
            if contract.status == "suspended":
                _, suspended_leader_id = self._vassal_entity(
                    contract.vassal_type, contract.vassal_id
                )
                suspended_leader = self.characters.get(suspended_leader_id)
                if suspended_leader is None or not suspended_leader.is_active(self.year):
                    report[contract_id] = {"status": contract.status}
                    continue
                contract.status = "active"
                self.record_history(
                    "vassal_resumed", self.sect.master_id, f"{contract_id} resumed"
                )
            if contract.status != "active":
                continue
            if (
                contract.duration_years is not None
                and self.year - contract.start_year >= contract.duration_years
            ):
                contract.status = "expired"
                self.record_history(
                    "vassal_expired", self.sect.master_id, f"{contract_id} expired"
                )
                report[contract_id] = {"status": contract.status}
                continue
            _, leader_id = self._vassal_entity(
                contract.vassal_type, contract.vassal_id
            )
            leader = self.characters.get(leader_id)
            if leader is None or not leader.is_active(self.year):
                contract.status = "suspended"
                self.record_history(
                    "vassal_suspended", self.sect.master_id, f"{contract_id} suspended"
                )
                report[contract_id] = {"status": contract.status}
                continue
            tribute = int(
                self._vassal_balance(contract)
                * float(contract.terms["tribute_rate"])
            )
            if tribute:
                self._spend_vassal(contract, tribute, f"Tribute from {contract_id}")
                self.transact(tribute, f"Vassal tribute {contract_id}", leader_id)
            required = contract.terms["military_obligation"]
            actual = self._vassal_power(contract)
            obligation_met = actual >= required
            if not obligation_met:
                leader.grievance = _clamp(leader.grievance + 5)
                self.sect.stability = _clamp(self.sect.stability - 1)
            if tribute or not obligation_met:
                self.record_history(
                    "vassal_updated",
                    leader_id,
                    f"{contract_id} tribute={tribute} obligation_met={obligation_met}",
                )
            report[contract_id] = {
                "status": contract.status,
                "tribute": tribute,
                "military": round(actual, 1),
                "obligation_met": obligation_met,
            }
        return report

    def deterrence_score(
        self, owner_type: str = "sect", owner_id: str | None = None
    ) -> float:
        owner_id = owner_id or self.sect.id
        self._army_owner(owner_type, owner_id)
        army_power = sum(
            self.army_power(army.id)
            for army in self.armies.values()
            if army.status == "active"
            and army.owner_type == owner_type
            and army.owner_id == owner_id
        )
        if owner_type == "sect":
            character_power = sum(
                max(0, character.power.get("military", 0))
                for character in self.characters.values()
                if character.is_active(self.year)
                and character.affiliation == "sect"
                and not self._is_vassal_character(character)
            )
            return round(army_power + character_power + self.vassal_military(owner_id), 1)
        leader_id = self._owner_leader_id(owner_type, owner_id)
        leader = self.characters.get(leader_id)
        leader_power = (
            max(0, leader.power.get("military", 0))
            if leader is not None and leader.is_active(self.year)
            else 0
        )
        return round(army_power + leader_power, 1)

    def deterrence_report(self) -> dict[str, Any]:
        return {
            "score": self.deterrence_score(),
            "armies": {
                army_id: self.army_power(army_id)
                for army_id, army in self.armies.items()
                if army.owner_type == "sect" and army.status == "active"
            },
            "vassal_military": self.vassal_military(),
            "active_wars": sum(
                1 for war in self.wars.values() if war.status == "active"
            ),
        }

    def _is_vassal_character(self, character: Character) -> bool:
        for contract in self.vassal_contracts.values():
            if contract.status not in {"active", "suspended"}:
                continue
            if contract.vassal_type == "character":
                if contract.vassal_id == character.id:
                    return True
            elif contract.vassal_type == "branch":
                if character.branch_id == contract.vassal_id:
                    return True
            elif contract.vassal_type == "clan":
                if character.clan_id == contract.vassal_id:
                    return True
            elif (
                contract.vassal_type == "faction"
                and character.faction_id == contract.vassal_id
            ):
                return True
        return False

    def _sect_war_characters(self) -> list[Character]:
        return [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.affiliation == "sect"
            and not self._is_vassal_character(character)
        ]

    def _war_participant_ids(self, war: War) -> set[str]:
        participant_ids = {
            character.id for character in self._sect_war_characters()
        }
        for mercenary_id in war.mercenary_ids:
            mercenary = self.characters.get(mercenary_id)
            if mercenary is not None and mercenary.is_active(self.year):
                participant_ids.add(mercenary.id)
        for contract_id in war.vassal_contract_ids:
            contract = self.vassal_contracts.get(contract_id)
            if contract is None or contract.status != "active":
                continue
            try:
                if contract.vassal_type == "character":
                    leader_id = contract.vassal_id
                else:
                    _, leader_id = self._vassal_entity(
                        contract.vassal_type, contract.vassal_id
                    )
            except (KeyError, ValueError):
                continue
            leader = self.characters.get(leader_id)
            if leader is not None and leader.is_active(self.year):
                participant_ids.add(leader.id)
        return participant_ids

    def _apply_attacker_losses(
        self, losses: int, character_ids: set[str] | None = None
    ) -> None:
        military_characters = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.power.get("military", 0) > 0
            and (character_ids is None or character.id in character_ids)
        ]
        if not military_characters:
            return
        per_character = max(1, losses // len(military_characters))
        for character in military_characters:
            character.power["military"] = max(
                0, character.power["military"] - per_character
            )

    def fight_war(
        self,
        war_id: str,
        support_branch_id: str | None = None,
        pill_support: int = 0,
    ) -> dict[str, Any]:
        if war_id not in self.wars:
            raise KeyError(war_id)
        war = self.wars[war_id]
        if war.status != "active":
            raise ValueError("War is not active")
        faction = self.factions.get(war.defender_id)
        if faction is None:
            raise KeyError(war.defender_id)
        if (
            not isinstance(pill_support, int)
            or isinstance(pill_support, bool)
            or pill_support < 0
        ):
            raise ValueError("Pill support must be a non-negative integer")
        participant_ids = self._war_participant_ids(war)
        attacker_power = sum(
            max(0, character.power.get("military", 0))
            for character in self._sect_war_characters()
        )
        attacker_power += sum(
            max(1, self.characters[mercenary_id].power.get("military", 0) // 2)
            for mercenary_id in war.mercenary_ids
            if mercenary_id in self.characters
            and self.characters[mercenary_id].is_active(self.year)
        )
        attacker_power += sum(
            self.army_power(army_id)
            for army_id in war.army_ids
            if army_id in self.armies
        )
        attacker_power += sum(
            self._vassal_power(self.vassal_contracts[contract_id])
            for contract_id in war.vassal_contract_ids
            if contract_id in self.vassal_contracts
        )
        attacker_power = max(0, attacker_power - war.supply_shortage * 5)
        if pill_support:
            if support_branch_id is None:
                raise ValueError("Support branch is required for pill support")
            branch = self.branches.get(support_branch_id)
            if branch is None:
                raise KeyError(support_branch_id)
            if branch.inventory.get("pill", 0) < pill_support:
                raise ValueError("Insufficient pills for war support")
            branch.inventory["pill"] -= pill_support
            attacker_power += pill_support * 2
        defender_power = faction.military + faction.territory_defense
        attacker_power += self.random.randint(0, 20)
        defender_power += self.random.randint(0, 20)
        war.rounds += 1
        if attacker_power > defender_power:
            war.status = "attacker_won"
            war.defender_losses = max(1, defender_power // 10)
            faction.military = max(0, faction.military - war.defender_losses)
            war.loot = min(max(1, defender_power // 20), faction.treasury)
            self._apply_army_losses(war.army_ids, war.defender_losses)
            if war.loot:
                faction.treasury -= war.loot
                faction.ledger.append(
                    {
                        "year": self.year,
                        "actor_id": self.sect.master_id,
                        "amount": -war.loot,
                        "balance": faction.treasury,
                        "description": f"Loot paid to {self.sect.name}",
                    }
                )
                self.transact(
                    war.loot, f"Loot from {faction.name}", self.sect.master_id
                )
            self.record_history(
                "war_won",
                self.sect.master_id,
                f"{self.sect.name} defeated {faction.name}",
            )
        elif defender_power > attacker_power:
            war.status = "defender_won"
            war.attacker_losses = max(1, attacker_power // 10)
            self._apply_attacker_losses(war.attacker_losses, participant_ids)
            self._apply_army_losses(war.army_ids, war.attacker_losses)
            war.defender_losses = max(1, attacker_power // 20)
            faction.military = max(0, faction.military - war.defender_losses)
            self.record_history(
                "war_defended",
                self.sect.master_id,
                f"{faction.name} repelled {self.sect.name}",
            )
        else:
            war.status = "stalemate"
            war.attacker_losses = max(1, attacker_power // 20)
            war.defender_losses = max(1, defender_power // 20)
            self._apply_attacker_losses(war.attacker_losses, participant_ids)
            self._apply_army_losses(war.army_ids, war.attacker_losses)
            faction.military = max(0, faction.military - war.defender_losses)
            self.record_history(
                "war_stalemate",
                self.sect.master_id,
                f"War with {faction.name} ended in stalemate",
            )
        return {
            "war_id": war.id,
            "status": war.status,
            "attacker_power": round(attacker_power, 1),
            "defender_power": round(defender_power, 1),
            "attacker_losses": war.attacker_losses,
            "defender_losses": war.defender_losses,
            "loot": war.loot,
        }
