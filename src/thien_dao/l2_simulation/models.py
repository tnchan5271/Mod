from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class WorldEvent:
    id: str
    year: int
    kind: str
    summary: str
    actor_ids: list[str] = field(default_factory=list)
    public: bool = True


@dataclass
class CraftRecipe:
    id: str
    name: str
    inputs: dict[str, int]
    outputs: dict[str, int]
    skill: str = "crafting"
    required_skill: int = 0
    duration_years: int = 1


@dataclass
class ProductionBatch:
    id: str
    recipe_id: str
    operator_id: str
    quantity: int
    branch_id: str | None = None
    character_id: str | None = None
    status: str = "active"
    progress: int = 0
    started_year: int = 0
    completed_year: int | None = None
    consumed: dict[str, int] = field(default_factory=dict)
    produced: dict[str, int] = field(default_factory=dict)
    refunded: bool = False


@dataclass
class TradeRoute:
    id: str
    name: str
    source_type: str
    source_id: str
    target_type: str
    target_id: str
    transport_years: int = 1


@dataclass
class Shipment:
    id: str
    route_id: str
    operator_id: str
    items: dict[str, int]
    status: str = "in_transit"
    progress: int = 0
    dispatched_year: int = 0
    delivered_year: int | None = None
    source_type: str | None = None
    source_id: str | None = None
    refunded: bool = False


@dataclass
class Territory:
    id: str
    name: str
    branch_id: str
    fertility: int = 70
    prosperity: int = 50
    defense: int = 50
    specialization: str = "balanced"
    buildings: dict[str, int] = field(default_factory=dict)


@dataclass
class War:
    id: str
    attacker_id: str
    defender_id: str
    status: str = "active"
    attacker_losses: int = 0
    defender_losses: int = 0
    loot: int = 0
    rounds: int = 0
    objective: str = "territory"
    supplies: dict[str, int] = field(default_factory=dict)
    supply_shortage: int = 0
    mercenary_ids: list[str] = field(default_factory=list)
    army_ids: list[str] = field(default_factory=list)
    vassal_contract_ids: list[str] = field(default_factory=list)


@dataclass
class MercenaryContract:
    id: str
    war_id: str
    mercenary_id: str
    fee: int
    status: str = "offered"


@dataclass
class Army:
    id: str
    name: str
    owner_type: str
    owner_id: str
    commander_id: str
    troop_count: int = 0
    equipment: dict[str, int] = field(default_factory=dict)
    supplies: dict[str, int] = field(default_factory=dict)
    morale: int = 70
    veterans: int = 0
    supply_shortage: int = 0
    status: str = "active"
    created_year: int = 0
