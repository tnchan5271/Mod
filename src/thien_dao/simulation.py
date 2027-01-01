from __future__ import annotations

import json
import random
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .kernel.constants import (
    AFFILIATIONS,
    AUTHORITY_DOMAINS,
    FAMILY_LAW_DEFAULTS,
    FAMILY_LAW_VALUES,
    ISSUE_WEIGHTS,
    LEGITIMACY_WEIGHTS,
    REPUTATION_DIMENSIONS,
    SUCCESSOR_RIGHTS,
    TIME_SKIP_THRESHOLD,
    TITLE_REQUIREMENTS,
    VASSAL_TYPES,
    WORLD_EVENT_LIMIT,
    HISTORY_LIMIT,
    SCHEMA_VERSION,
)
from .kernel.math import clamp as _clamp
from .kernel.persistence import read_json_with_backup, write_json_atomic
from .l1_social.relationships import RelationshipMixin
from .l1_social.contracts import ContractMixin
from .l1_social.authority import AuthorityMixin
from .l1_social.ownership import OwnershipMixin
from .l1_social.reputation import ReputationMixin
from .l1_social.identity import IdentityMixin
from .l1_social.party import PartyMixin
from .l1_social.memory import MemoryMixin
from .l1_social.power import PowerMixin
from .l1_social.models import (
    Branch,
    Character,
    Clan,
    Contract,
    ElderSeat,
    Faction,
    Favor,
    FamilyLink,
    Goal,
    Marriage,
    Memory,
    Order,
    Party,
    PartyInvitation,
    PartyTask,
    PersonalContract,
    PersonalLegacy,
    ReputationChange,
    Sect,
    SocialRole,
    TanTu,
    VassalContract,
)
from .l2_simulation.chronicle import ChronicleMixin
from .l2_simulation.diplomacy import DiplomacyMixin
from .l2_simulation.dynasty import DynastyMixin
from .l2_simulation.economy import EconomyMixin
from .l2_simulation.military import MilitaryMixin
from .l2_simulation.politics import PoliticsMixin
from .l2_simulation.orders import OrderMixin
from .l2_simulation.scheduler import SchedulerMixin
from .l2_simulation.constants import (
    ARMY_OWNER_TYPES,
    TERRITORY_BUILDING_COSTS,
    TERRITORY_SPECIALIZATIONS,
    WAR_OBJECTIVES,
)
from .l2_simulation.models import (
    Army,
    CraftRecipe,
    MercenaryContract,
    ProductionBatch,
    Shipment,
    Territory,
    TradeRoute,
    War,
    WorldEvent,
)

def _tupleize(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_tupleize(item) for item in value)
    return value


class Simulation(RelationshipMixin, ContractMixin, AuthorityMixin, OwnershipMixin, ReputationMixin, MemoryMixin, EconomyMixin, MilitaryMixin, DynastyMixin, SchedulerMixin, DiplomacyMixin, ChronicleMixin, PoliticsMixin, OrderMixin, PowerMixin, IdentityMixin, PartyMixin):
    def __init__(self, sect: Sect, seed: int = 1) -> None:
        self.sect = sect
        self.seed = seed
        self.random = random.Random(seed)
        self.year = 0
        self.characters: dict[str, Character] = {}
        self.branches: dict[str, Branch] = {}
        self.clans: dict[str, Clan] = {}
        self.marriages: dict[str, Marriage] = {}
        self.family_links: dict[str, FamilyLink] = {}
        self.tan_tu: dict[str, TanTu] = {}
        self.contracts: dict[str, Contract] = {}
        self.orders: dict[str, Order] = {}
        self.territories: dict[str, Territory] = {}
        self.factions: dict[str, Faction] = {}
        self.wars: dict[str, War] = {}
        self.personal_contracts: dict[str, PersonalContract] = {}
        self.favors: dict[str, Favor] = {}
        self.reputation_changes: dict[str, ReputationChange] = {}
        self.world_events: dict[str, WorldEvent] = {}
        self.world_event_sequence = 0
        self.legacies: dict[str, PersonalLegacy] = {}
        self.parties: dict[str, Party] = {}
        self.party_sequence = 0
        self.party_invitations: dict[str, PartyInvitation] = {}
        self.party_tasks: dict[str, PartyTask] = {}
        self.elder_seats: dict[str, ElderSeat] = {}
        self.craft_recipes: dict[str, CraftRecipe] = {}
        self.production_batches: dict[str, ProductionBatch] = {}
        self.trade_routes: dict[str, TradeRoute] = {}
        self.shipments: dict[str, Shipment] = {}
        self.mercenary_contracts: dict[str, MercenaryContract] = {}
        self.armies: dict[str, Army] = {}
        self.vassal_contracts: dict[str, VassalContract] = {}
        self.intelligence: dict[str, dict[str, dict[str, Any]]] = {}


    def reveal_intelligence(
        self, observer_id: str, target_id: str
    ) -> dict[str, Any]:
        observer = self.characters.get(observer_id)
        if observer is None:
            raise KeyError(observer_id)
        target = self.characters.get(target_id)
        if target is None:
            raise KeyError(target_id)
        confidence = _clamp(30 + observer.administration // 2)
        info = {
            "year": self.year,
            "confidence": confidence,
            "secrets": deepcopy(target.secrets),
        }
        self.intelligence.setdefault(observer_id, {})[target_id] = info
        return deepcopy(info)

    def observe_character(self, observer_id: str, target_id: str) -> dict[str, Any]:
        observer = self.characters.get(observer_id)
        if observer is None:
            raise KeyError(observer_id)
        target = self.characters.get(target_id)
        if target is None:
            raise KeyError(target_id)
        result = {
            "id": target.id,
            "name": target.name,
            "role": target.role,
            "cultivation": target.cultivation,
            "age": target.age,
            "alive": target.alive,
            "intel": {"confidence": 0, "secrets": {}},
        }
        intel = self.intelligence.get(observer_id, {}).get(target_id)
        if intel is not None:
            result["intel"] = deepcopy(intel)
        return result


    def snapshot(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "seed": self.seed,
            "year": self.year,
            "sect": asdict(self.sect),
            "characters": {
                character_id: asdict(character)
                for character_id, character in self.characters.items()
            },
            "branches": {
                branch_id: asdict(branch)
                for branch_id, branch in self.branches.items()
            },
            "clans": {
                clan_id: asdict(clan) for clan_id, clan in self.clans.items()
            },
            "marriages": {
                marriage_id: asdict(marriage)
                for marriage_id, marriage in self.marriages.items()
            },
            "family_links": {
                link_id: asdict(link) for link_id, link in self.family_links.items()
            },
            "tan_tu": {
                group_id: asdict(group) for group_id, group in self.tan_tu.items()
            },
            "contracts": {
                branch_id: asdict(contract)
                for branch_id, contract in self.contracts.items()
            },
            "orders": {
                order_id: asdict(order) for order_id, order in self.orders.items()
            },
            "territories": {
                territory_id: asdict(territory)
                for territory_id, territory in self.territories.items()
            },
            "factions": {
                faction_id: asdict(faction)
                for faction_id, faction in self.factions.items()
            },
            "wars": {
                war_id: asdict(war) for war_id, war in self.wars.items()
            },
            "personal_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.personal_contracts.items()
            },
            "favors": {
                favor_id: asdict(favor) for favor_id, favor in self.favors.items()
            },
            "reputation_changes": {
                change_id: asdict(change)
                for change_id, change in self.reputation_changes.items()
            },
            "world_events": {
                event_id: asdict(event)
                for event_id, event in self.world_events.items()
            },
            "world_event_sequence": self.world_event_sequence,
            "legacies": {
                legacy_id: asdict(legacy)
                for legacy_id, legacy in self.legacies.items()
            },
            "parties": {
                party_id: asdict(party) for party_id, party in self.parties.items()
            },
            "party_sequence": self.party_sequence,
            "party_invitations": {
                invitation_id: asdict(invitation)
                for invitation_id, invitation in self.party_invitations.items()
            },
            "party_tasks": {
                task_id: asdict(task) for task_id, task in self.party_tasks.items()
            },
            "elder_seats": {
                seat_id: asdict(seat) for seat_id, seat in self.elder_seats.items()
            },
            "craft_recipes": {
                recipe_id: asdict(recipe)
                for recipe_id, recipe in self.craft_recipes.items()
            },
            "production_batches": {
                batch_id: asdict(batch)
                for batch_id, batch in self.production_batches.items()
            },
            "trade_routes": {
                route_id: asdict(route)
                for route_id, route in self.trade_routes.items()
            },
            "shipments": {
                shipment_id: asdict(shipment)
                for shipment_id, shipment in self.shipments.items()
            },
            "mercenary_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.mercenary_contracts.items()
            },
            "armies": {
                army_id: asdict(army) for army_id, army in self.armies.items()
            },
            "vassal_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.vassal_contracts.items()
            },
            "intelligence": deepcopy(self.intelligence),
            "random_state": self.random.getstate(),
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> Simulation:
        schema_version = data.get("schema_version", 1)
        if (
            not isinstance(schema_version, int)
            or isinstance(schema_version, bool)
            or schema_version < 1
        ):
            raise ValueError("Invalid snapshot schema version")
        if schema_version > SCHEMA_VERSION:
            raise ValueError(f"Unsupported snapshot schema version: {schema_version}")
        simulation = cls(Sect(**data["sect"]), seed=data.get("seed", 1))
        simulation.year = data["year"]
        for character_id, raw in data["characters"].items():
            values = dict(raw)
            values["memories"] = [
                Memory(**memory) for memory in values.get("memories", [])
            ]
            values["goals"] = [Goal(**goal) for goal in values.get("goals", [])]
            values["social_roles"] = [
                SocialRole(**role) for role in values.get("social_roles", [])
            ]
            simulation.characters[character_id] = Character(**values)
        simulation.branches = {
            branch_id: Branch(**raw)
            for branch_id, raw in data["branches"].items()
        }
        simulation.clans = {
            clan_id: Clan(**raw) for clan_id, raw in data["clans"].items()
        }
        simulation.marriages = {}
        for marriage_id, raw in data.get("marriages", {}).items():
            marriage = Marriage(**raw)
            if marriage.status == "active":
                if "character_consent" not in raw:
                    marriage.character_consent = True
                if "spouse_consent" not in raw:
                    marriage.spouse_consent = True
            simulation.marriages[marriage_id] = marriage
        simulation.family_links = {
            link_id: FamilyLink(**raw)
            for link_id, raw in data.get("family_links", {}).items()
        }
        simulation.tan_tu = {
            group_id: TanTu(**raw)
            for group_id, raw in data.get("tan_tu", {}).items()
        }
        simulation.contracts = {
            branch_id: Contract(**raw)
            for branch_id, raw in data["contracts"].items()
        }
        simulation.orders = {
            order_id: Order(**raw)
            for order_id, raw in data.get("orders", {}).items()
        }
        simulation.territories = {
            territory_id: Territory(**raw)
            for territory_id, raw in data.get("territories", {}).items()
        }
        simulation.factions = {
            faction_id: Faction(**raw)
            for faction_id, raw in data.get("factions", {}).items()
        }
        simulation.wars = {
            war_id: War(**raw) for war_id, raw in data.get("wars", {}).items()
        }
        simulation.personal_contracts = {
            contract_id: PersonalContract(**raw)
            for contract_id, raw in data.get("personal_contracts", {}).items()
        }
        simulation.favors = {
            favor_id: Favor(**raw)
            for favor_id, raw in data.get("favors", {}).items()
        }
        simulation.reputation_changes = {
            change_id: ReputationChange(**raw)
            for change_id, raw in data.get("reputation_changes", {}).items()
        }
        simulation.world_events = {
            event_id: WorldEvent(**raw)
            for event_id, raw in data.get("world_events", {}).items()
        }
        stored_sequence = data.get("world_event_sequence", 0)
        if (
            not isinstance(stored_sequence, int)
            or isinstance(stored_sequence, bool)
            or stored_sequence < 0
        ):
            raise ValueError("Invalid world event sequence")
        simulation.world_event_sequence = max(
            stored_sequence, simulation._world_event_id_ceiling()
        )
        while len(simulation.world_events) > WORLD_EVENT_LIMIT:
            del simulation.world_events[next(iter(simulation.world_events))]
        simulation.sect.history = simulation.sect.history[-HISTORY_LIMIT:]
        simulation.legacies = {
            legacy_id: PersonalLegacy(**raw)
            for legacy_id, raw in data.get("legacies", {}).items()
        }
        simulation.parties = {
            party_id: Party(**raw)
            for party_id, raw in data.get("parties", {}).items()
        }
        simulation.party_invitations = {
            invitation_id: PartyInvitation(**raw)
            for invitation_id, raw in data.get("party_invitations", {}).items()
        }
        simulation.party_tasks = {
            task_id: PartyTask(**raw)
            for task_id, raw in data.get("party_tasks", {}).items()
        }
        simulation.party_sequence = max(
            data.get("party_sequence", 0), simulation._party_id_ceiling()
        )
        simulation.elder_seats = {
            seat_id: ElderSeat(**raw)
            for seat_id, raw in data.get("elder_seats", {}).items()
        }
        simulation.craft_recipes = {
            recipe_id: CraftRecipe(**raw)
            for recipe_id, raw in data.get("craft_recipes", {}).items()
        }
        simulation.production_batches = {
            batch_id: ProductionBatch(**raw)
            for batch_id, raw in data.get("production_batches", {}).items()
        }
        simulation.trade_routes = {
            route_id: TradeRoute(**raw)
            for route_id, raw in data.get("trade_routes", {}).items()
        }
        simulation.shipments = {
            shipment_id: Shipment(**raw)
            for shipment_id, raw in data.get("shipments", {}).items()
        }
        simulation.mercenary_contracts = {
            contract_id: MercenaryContract(**raw)
            for contract_id, raw in data.get("mercenary_contracts", {}).items()
        }
        simulation.armies = {
            army_id: Army(**raw)
            for army_id, raw in data.get("armies", {}).items()
        }
        simulation.vassal_contracts = {
            contract_id: VassalContract(**raw)
            for contract_id, raw in data.get("vassal_contracts", {}).items()
        }
        simulation.intelligence = deepcopy(data.get("intelligence", {}))
        simulation.random.setstate(_tupleize(data["random_state"]))
        return simulation

    def save(self, path: str | Path) -> None:
        payload = json.dumps(self.snapshot(), ensure_ascii=False, indent=2)
        write_json_atomic(Path(path), payload)

    @classmethod
    def load(cls, path: str | Path) -> Simulation:
        return cls.from_snapshot(read_json_with_backup(Path(path)))
