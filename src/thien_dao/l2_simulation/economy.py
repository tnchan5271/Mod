from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.math import clamp as _clamp
from ..l1_social.models import Branch
from .constants import TERRITORY_BUILDING_COSTS, TERRITORY_SPECIALIZATIONS
from .models import CraftRecipe, ProductionBatch, Shipment, TradeRoute


class EconomyMixin:
    def build_territory(self, territory_id: str, building: str) -> dict[str, Any]:
        if territory_id not in self.territories:
            raise KeyError(territory_id)
        if building not in TERRITORY_BUILDING_COSTS:
            raise ValueError(f"Unknown territory building: {building}")
        territory = self.territories[territory_id]
        cost = TERRITORY_BUILDING_COSTS[building]
        if self.sect.treasury < cost:
            raise ValueError("Insufficient sect treasury")
        self.transact(-cost, f"{territory.name} built {building}", self.sect.master_id)
        territory.buildings[building] = territory.buildings.get(building, 0) + 1
        if building == "linh_dien":
            territory.prosperity = _clamp(territory.prosperity + 5)
        elif building == "dan_cac":
            territory.prosperity = _clamp(territory.prosperity + 3)
        elif building == "ho_son_dai_tran":
            territory.defense = _clamp(territory.defense + 10)
        self.record_history(
            "territory_built",
            self.sect.master_id,
            f"{territory.name} built {building}",
        )
        return {"built": building, "cost": cost, "territory_id": territory_id}

    def specialize_territory(
        self, territory_id: str, specialization: str
    ) -> dict[str, Any]:
        if territory_id not in self.territories:
            raise KeyError(territory_id)
        if specialization not in TERRITORY_SPECIALIZATIONS:
            raise ValueError(f"Unknown territory specialization: {specialization}")
        territory = self.territories[territory_id]
        territory.specialization = specialization
        self.record_history(
            "territory_specialized",
            self.sect.master_id,
            f"{territory.name} specialized {specialization}",
        )
        return {"specialization": specialization, "territory_id": territory_id}

    def update_territories(self) -> None:
        for territory in list(self.territories.values()):
            branch = self.branches.get(territory.branch_id)
            if branch is None:
                continue
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year):
                continue
            production = (
                max(1, territory.fertility // 10)
                + territory.buildings.get("linh_dien", 0) * 2
            )
            if territory.specialization == "herb_farm":
                production += max(1, production // 2)
            branch.inventory["herb"] = branch.inventory.get("herb", 0) + production
            previous_fertility = territory.fertility
            territory.fertility = max(
                0, territory.fertility - max(1, production // 20)
            )
            if previous_fertility >= 20 and territory.fertility < 20:
                self.record_history(
                    "territory_depleted",
                    self.sect.master_id,
                    f"{territory.name} fertility depleted",
                )
            if territory.specialization == "trade":
                territory.prosperity = _clamp(territory.prosperity + 2)
                if branch.inventory.get("herb", 0) > 0 and self.sect.treasury >= 2:
                    self._sell_branch_goods(branch, {"herb": 1}, 2, leader.id)
            elif territory.specialization == "military":
                territory.defense = _clamp(territory.defense + 1)
            elif (
                territory.specialization == "alchemy"
                and territory.buildings.get("dan_cac", 0) > 0
            ):
                territory.prosperity = _clamp(territory.prosperity + 1)

    def create_trade_route(
        self,
        name: str,
        source_type: str,
        source_id: str,
        target_type: str,
        target_id: str,
        transport_years: int = 1,
    ) -> TradeRoute:
        if not isinstance(name, str) or not name:
            raise ValueError("Trade route name cannot be empty")
        if (source_type, source_id) == (target_type, target_id):
            raise ValueError("Trade route endpoints must differ")
        if (
            not isinstance(transport_years, int)
            or isinstance(transport_years, bool)
            or transport_years <= 0
        ):
            raise ValueError("Transport time must be a positive integer")
        self._owner_inventory(source_type, source_id)
        self._owner_inventory(target_type, target_id)
        route = TradeRoute(
            id=f"trade_route_{len(self.trade_routes)}",
            name=name,
            source_type=source_type,
            source_id=source_id,
            target_type=target_type,
            target_id=target_id,
            transport_years=transport_years,
        )
        self.trade_routes[route.id] = route
        self.record_history(
            "trade_route_created", self.sect.master_id, f"Created {name}"
        )
        return route

    def _shipment_source_inventory(self, shipment: Shipment) -> dict[str, int]:
        if shipment.source_type and shipment.source_id:
            return self._owner_inventory(shipment.source_type, shipment.source_id)
        route = self.trade_routes.get(shipment.route_id)
        if route is None:
            raise KeyError(shipment.route_id)
        return self._owner_inventory(route.source_type, route.source_id)

    def _refund_shipment(self, shipment: Shipment) -> None:
        if shipment.refunded:
            return
        inventory = self._shipment_source_inventory(shipment)
        for item, count in shipment.items.items():
            inventory[item] = inventory.get(item, 0) + count
        shipment.refunded = True

    def dispatch_shipment(
        self, route_id: str, operator_id: str, items: dict[str, int]
    ) -> Shipment:
        route = self.trade_routes.get(route_id)
        if route is None:
            raise KeyError(route_id)
        operator = self._get_active_character(operator_id)
        if not isinstance(items, dict) or not items:
            raise ValueError("Shipment items cannot be empty")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
            ):
                raise ValueError("Invalid shipment item")
        if route.source_type == "branch":
            source = self.branches.get(route.source_id)
            if source is None:
                raise KeyError(route.source_id)
            if operator_id != source.leader_id:
                raise ValueError("Only the source branch leader can dispatch")
        elif route.source_type == "clan":
            source = self.clans.get(route.source_id)
            if source is None:
                raise KeyError(route.source_id)
            if operator_id != source.leader_id:
                raise ValueError("Only the source clan leader can dispatch")
        elif route.source_type == "sect":
            if route.source_id != self.sect.id or operator_id != self.sect.master_id:
                raise ValueError("Only the sect master can dispatch sect goods")
        elif route.source_type == "character":
            if operator_id != route.source_id:
                raise ValueError("Personal shipment requires the owner as operator")
        else:
            raise ValueError(f"Unknown shipment source type: {route.source_type}")
        source_inventory = self._owner_inventory(route.source_type, route.source_id)
        for item, count in items.items():
            if source_inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            source_inventory[item] -= count
        shipment = Shipment(
            id=f"shipment_{len(self.shipments)}",
            route_id=route_id,
            operator_id=operator_id,
            items=deepcopy(items),
            dispatched_year=self.year,
            source_type=route.source_type,
            source_id=route.source_id,
        )
        self.shipments[shipment.id] = shipment
        self.record_history(
            "shipment_dispatched",
            operator_id,
            f"{operator.name} dispatched goods on {route.name}",
        )
        return shipment

    def update_shipments(self) -> None:
        for shipment in list(self.shipments.values()):
            if shipment.status != "in_transit":
                continue
            route = self.trade_routes.get(shipment.route_id)
            if route is None:
                try:
                    self._refund_shipment(shipment)
                except (KeyError, ValueError):
                    continue
                shipment.status = "failed"
                continue
            shipment.progress += 1
            if shipment.progress < route.transport_years:
                continue
            try:
                target_inventory = self._owner_inventory(
                    route.target_type, route.target_id
                )
            except (KeyError, ValueError):
                try:
                    self._refund_shipment(shipment)
                except (KeyError, ValueError):
                    continue
                shipment.status = "failed"
                continue
            for item, count in shipment.items.items():
                target_inventory[item] = target_inventory.get(item, 0) + count
            shipment.status = "delivered"
            shipment.delivered_year = self.year
            self.record_history(
                "shipment_delivered",
                shipment.operator_id,
                f"{shipment.operator_id} delivered goods on {route.name}",
            )
            self.record_world_event(
                "shipment_delivered",
                f"Goods delivered on {route.name}",
                actor_ids=[shipment.operator_id],
                public=False,
            )

    def cancel_shipment(self, shipment_id: str) -> dict[str, Any]:
        shipment = self.shipments.get(shipment_id)
        if shipment is None:
            raise KeyError(shipment_id)
        if shipment.status != "in_transit":
            raise ValueError("Shipment is not in transit")
        route = self.trade_routes.get(shipment.route_id)
        try:
            self._refund_shipment(shipment)
        except (KeyError, ValueError) as error:
            raise ValueError(
                "Shipment source is unavailable; shipment remains in transit"
            ) from error
        shipment.status = "cancelled"
        shipment.delivered_year = self.year
        route_name = route.name if route is not None else shipment.route_id
        self.record_history(
            "shipment_cancelled",
            shipment.operator_id,
            f"{shipment.operator_id} cancelled shipment on {route_name}",
        )
        return {"status": shipment.status, "refunded": deepcopy(shipment.items)}

    def _production_inventory(
        self, branch_id: str | None, character_id: str | None
    ) -> dict[str, int]:
        if (branch_id is None) == (character_id is None):
            raise ValueError("Choose exactly one production owner")
        if branch_id is not None:
            branch = self.branches.get(branch_id)
            if branch is None:
                raise KeyError(branch_id)
            return branch.inventory
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        return character.inventory

    def register_recipe(
        self,
        recipe_id: str,
        name: str,
        inputs: dict[str, int],
        outputs: dict[str, int],
        skill: str = "crafting",
        required_skill: int = 0,
        duration_years: int = 1,
    ) -> CraftRecipe:
        if not recipe_id or recipe_id in self.craft_recipes:
            raise ValueError("Recipe id must be unique and non-empty")
        if not isinstance(name, str) or not name:
            raise ValueError("Recipe name cannot be empty")
        if not isinstance(skill, str) or not skill:
            raise ValueError("Recipe skill cannot be empty")
        if (
            not isinstance(required_skill, int)
            or isinstance(required_skill, bool)
            or required_skill < 0
        ):
            raise ValueError("Required skill must be a non-negative integer")
        if (
            not isinstance(duration_years, int)
            or isinstance(duration_years, bool)
            or duration_years <= 0
        ):
            raise ValueError("Recipe duration must be a positive integer")
        for label, values in (("inputs", inputs), ("outputs", outputs)):
            if not isinstance(values, dict) or not values:
                raise ValueError(f"Recipe {label} cannot be empty")
            for item, count in values.items():
                if (
                    not isinstance(item, str)
                    or not item
                    or not isinstance(count, int)
                    or isinstance(count, bool)
                    or count <= 0
                ):
                    raise ValueError(f"Invalid recipe {label} item")
        recipe = CraftRecipe(
            id=recipe_id,
            name=name,
            inputs=deepcopy(inputs),
            outputs=deepcopy(outputs),
            skill=skill,
            required_skill=required_skill,
            duration_years=duration_years,
        )
        self.craft_recipes[recipe_id] = recipe
        self.record_history(
            "recipe_registered", self.sect.master_id, f"Registered {name}"
        )
        return recipe

    def start_production(
        self,
        recipe_id: str,
        quantity: int,
        operator_id: str,
        branch_id: str | None = None,
        character_id: str | None = None,
    ) -> ProductionBatch:
        recipe = self.craft_recipes.get(recipe_id)
        if recipe is None:
            raise KeyError(recipe_id)
        operator = self._get_active_character(operator_id)
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError("Production quantity must be a positive integer")
        if (branch_id is None) == (character_id is None):
            raise ValueError("Choose exactly one production owner")
        if branch_id is not None:
            branch = self.branches.get(branch_id)
            if branch is None:
                raise KeyError(branch_id)
            if operator_id != branch.leader_id:
                raise ValueError("Only the branch leader can use branch inventory")
        else:
            owner = self.characters.get(character_id)
            if owner is None:
                raise KeyError(character_id)
            if operator_id != character_id:
                raise ValueError("Personal production requires the owner as operator")
        if getattr(operator, recipe.skill, 0) < recipe.required_skill:
            raise ValueError("Operator skill is too low")
        inventory = self._production_inventory(branch_id, character_id)
        consumed = {
            item: count * quantity for item, count in recipe.inputs.items()
        }
        for item, count in consumed.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in consumed.items():
            inventory[item] -= count
        batch = ProductionBatch(
            id=f"production_{len(self.production_batches)}",
            recipe_id=recipe_id,
            operator_id=operator_id,
            quantity=quantity,
            branch_id=branch_id,
            character_id=character_id,
            started_year=self.year,
            consumed=consumed,
        )
        self.production_batches[batch.id] = batch
        self.record_history(
            "production_started",
            operator_id,
            f"{operator.name} started {recipe.name} x{quantity}",
        )
        return batch

    def _refund_production(self, batch: ProductionBatch) -> None:
        if batch.refunded:
            return
        inventory = self._production_inventory(
            batch.branch_id, batch.character_id
        )
        for item, count in batch.consumed.items():
            inventory[item] = inventory.get(item, 0) + count
        batch.refunded = True

    def update_production(self) -> None:
        for batch in list(self.production_batches.values()):
            if batch.status != "active":
                continue
            recipe = self.craft_recipes.get(batch.recipe_id)
            if recipe is None:
                try:
                    self._refund_production(batch)
                except (KeyError, ValueError):
                    continue
                batch.status = "failed"
                continue
            operator = self.characters.get(batch.operator_id)
            if operator is None or not operator.is_active(self.year):
                continue
            try:
                inventory = self._production_inventory(
                    batch.branch_id, batch.character_id
                )
            except (KeyError, ValueError):
                continue
            batch.progress += 1
            required_years = recipe.duration_years * batch.quantity
            if batch.progress < required_years:
                continue
            skill_value = getattr(operator, recipe.skill, 0)
            bonus = min(
                0.5, max(0.0, (skill_value - recipe.required_skill) / 200)
            )
            for item, count in recipe.outputs.items():
                produced = max(
                    1, int(count * batch.quantity * (1 + bonus) + 0.5)
                )
                inventory[item] = inventory.get(item, 0) + produced
                batch.produced[item] = batch.produced.get(item, 0) + produced
            batch.status = "completed"
            batch.completed_year = self.year
            self.record_history(
                "production_completed",
                batch.operator_id,
                f"{operator.name} completed {recipe.name}",
            )
            self.record_world_event(
                "production_completed",
                f"{operator.name} completed {recipe.name}",
                actor_ids=[batch.operator_id],
                public=False,
            )

    def cancel_production(self, batch_id: str) -> dict[str, Any]:
        batch = self.production_batches.get(batch_id)
        if batch is None:
            raise KeyError(batch_id)
        if batch.status != "active":
            raise ValueError("Production batch is not active")
        try:
            self._refund_production(batch)
        except (KeyError, ValueError) as error:
            raise ValueError(
                "Production owner is unavailable; batch remains active"
            ) from error
        batch.status = "cancelled"
        batch.completed_year = self.year
        self.record_history(
            "production_cancelled",
            batch.operator_id,
            f"{batch.operator_id} cancelled {batch.recipe_id}",
        )
        return {"status": batch.status, "refunded": deepcopy(batch.consumed)}

    def _sell_branch_goods(
        self,
        branch: Branch,
        items: dict[str, int],
        price: int,
        actor_id: str,
    ) -> None:
        if not items or not isinstance(price, int) or isinstance(price, bool) or price <= 0:
            raise ValueError("Branch sale requires items and a positive price")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
                or branch.inventory.get(item, 0) < count
            ):
                raise ValueError(f"Insufficient {item} for branch sale")
        if self.sect.treasury < price:
            raise ValueError("Insufficient sect treasury for branch sale")
        for item, count in items.items():
            branch.inventory[item] -= count
            if branch.inventory[item] == 0:
                del branch.inventory[item]
            self.sect.inventory[item] = self.sect.inventory.get(item, 0) + count
        self.transact(-price, f"{branch.name} sold goods", actor_id)
        branch.treasury += price
        branch.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": price,
                "balance": branch.treasury,
                "description": f"Sale to {self.sect.name}",
            }
        )

    def produce(self) -> None:
        for branch in self.branches.values():
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year) or leader.crafting <= 0:
                continue
            herb_count = branch.inventory.get("herb", 0)
            batches = min(herb_count // 2, max(1, leader.crafting // 20))
            if batches <= 0:
                continue
            branch.inventory["herb"] = herb_count - batches * 2
            branch.inventory["pill"] = branch.inventory.get("pill", 0) + batches
            contract = self.contracts.get(branch.id)
            if contract is None:
                continue
            reserve = int(self.sect.policies.get("production_reserve", 0))
            available = max(0, branch.inventory["pill"] - reserve)
            delivered = min(
                contract.production_obligation,
                available,
                self.sect.treasury // 2,
            )
            if delivered <= 0:
                continue
            self._sell_branch_goods(
                branch, {"pill": delivered}, delivered * 2, leader.id
            )

    def collect_tribute(self) -> None:
        for branch in self.branches.values():
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year):
                continue
            contract = self.contracts.get(branch.id)
            if contract is None:
                continue
            cap = float(self.sect.policies.get("tribute_rate_cap", 1.0))
            rate = max(0.0, min(1.0, contract.tribute_rate, cap))
            tribute = int(branch.treasury * rate)
            if tribute <= 0:
                continue
            branch.treasury -= tribute
            branch.ledger.append(
                {
                    "year": self.year,
                    "actor_id": leader.id,
                    "amount": -tribute,
                    "balance": branch.treasury,
                    "description": f"Tribute to {self.sect.name}",
                }
            )
            self.transact(tribute, f"{branch.name} paid tribute", leader.id)
