from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

POWER_SOURCES = (
    "cultivation",
    "office",
    "wealth",
    "military",
    "relationships",
    "doctrine",
)

AFFILIATIONS = ("sect", "clan", "tan_tu")

REPUTATION_DIMENSIONS = (
    "uy_danh",
    "uy_tin",
    "hung_danh",
    "nghia_danh",
    "dao_danh",
    "nghe_danh",
    "thuong_tin",
)

TITLE_REQUIREMENTS = {
    "sword_victories": ("Thanh Y Kiếm Khách", 3),
    "pill_masterworks": ("Đan Đạo Tông Sư", 3),
    "contracts_fulfilled": ("Nhất Nặc Thiên Kim", 5),
    "protectees_saved": ("Hộ Đạo Chân Nhân", 3),
    "massacres": ("Huyết Thủ Lão Ma", 3),
    "doctrine_students": ("Thiên Hạ Chi Sư", 10),
}

ISSUE_WEIGHTS = {
    "sect_leadership": {
        "cultivation": 3.0,
        "office": 2.0,
        "wealth": 1.0,
        "military": 2.0,
        "relationships": 2.0,
        "doctrine": 3.0,
    },
    "resource_distribution": {
        "cultivation": 0.5,
        "office": 3.0,
        "wealth": 3.0,
        "military": 0.5,
        "relationships": 1.0,
        "doctrine": 2.0,
    },
    "war": {
        "cultivation": 3.0,
        "office": 1.0,
        "wealth": 1.0,
        "military": 5.0,
        "relationships": 1.0,
        "doctrine": 0.5,
    },
    "production": {
        "cultivation": 0.5,
        "office": 2.0,
        "wealth": 4.0,
        "military": 0.5,
        "relationships": 1.0,
        "doctrine": 1.0,
    },
}

SUCCESSOR_RIGHTS = (
    "chinh_quyen",
    "dao_thong",
    "tai_san",
    "quan_quyen",
    "huyet_mach",
    "quan_he_phu_thuoc",
    "su_mon",
)

LEGITIMACY_WEIGHTS = {
    "di_chieu": 3.0,
    "huyet_thong": 2.0,
    "su_thua": 2.0,
    "canh_gioi": 2.0,
    "cong_lao": 1.0,
    "truong_lao": 2.0,
    "tin_vat": 1.0,
    "chu_ha": 1.0,
}

AUTHORITY_DOMAINS = (
    "sect_leadership",
    "war",
    "production",
    "resource_distribution",
)

WAR_OBJECTIVES = ("territory", "tribute", "rescue", "hunt", "defend")
ARMY_OWNER_TYPES = ("sect", "branch", "clan", "character")
VASSAL_TYPES = ("branch", "clan", "faction", "character")

FAMILY_LAW_DEFAULTS = {
    "succession": "designated",
    "marriage": "free",
    "inheritance": "primogeniture",
    "discipline": "family",
}

FAMILY_LAW_VALUES = {
    "succession": ("designated", "primogeniture", "strongest", "council"),
    "marriage": ("free", "clan_only", "no_close_relative"),
    "inheritance": ("primogeniture", "equal", "leader"),
    "discipline": ("family", "sect", "pardon"),
}

TERRITORY_SPECIALIZATIONS = (
    "balanced",
    "herb_farm",
    "alchemy",
    "military",
    "trade",
)

TERRITORY_BUILDING_COSTS = {
    "linh_dien": 100,
    "dan_cac": 200,
    "ho_son_dai_tran": 150,
}


@dataclass
class Memory:
    year: int
    kind: str
    summary: str
    weight: int = 1


@dataclass
class Goal:
    id: str
    kind: str
    target: str
    required: int = 100
    progress: int = 0
    completed: bool = False


@dataclass
class Order:
    id: str
    issuer_id: str
    assignee_id: str
    kind: str
    target: str
    required: int = 100
    progress: int = 0
    status: str = "pending"


@dataclass
class SocialRole:
    id: str
    kind: str
    organization_id: str | None = None
    terms: dict[str, Any] = field(default_factory=dict)
    since_year: int = 0
    expires_year: int | None = None
    active: bool = True


@dataclass
class PersonalContract:
    id: str
    patron_id: str
    client_id: str
    kind: str
    start_year: int
    duration_years: int
    terms: dict[str, Any] = field(default_factory=dict)
    status: str = "offered"
    role_id: str | None = None


@dataclass
class Favor:
    id: str
    creditor_id: str
    debtor_id: str
    kind: str
    weight: int = 1
    year: int = 0
    status: str = "open"


@dataclass
class ReputationChange:
    id: str
    character_id: str
    dimension: str
    amount: int
    scope: str
    year: int
    deliver_year: int
    witness_ids: list[str] = field(default_factory=list)
    status: str = "pending"


@dataclass
class WorldEvent:
    id: str
    year: int
    kind: str
    summary: str
    actor_ids: list[str] = field(default_factory=list)
    public: bool = True


@dataclass
class PersonalLegacy:
    id: str
    owner_id: str
    kind: str
    target_id: str | None = None
    terms: dict[str, Any] = field(default_factory=dict)
    year: int = 0
    status: str = "open"
    claimed_by: str | None = None


@dataclass
class Party:
    id: str
    name: str
    leader_id: str
    member_ids: list[str] = field(default_factory=list)
    created_year: int = 0


@dataclass
class PartyInvitation:
    id: str
    party_id: str
    invitee_id: str
    year: int
    status: str = "pending"


@dataclass
class PartyTask:
    id: str
    party_id: str
    kind: str
    target: str
    required: int = 100
    progress: int = 0
    status: str = "open"
    accepted_by: list[str] = field(default_factory=list)
    declined_by: list[str] = field(default_factory=list)


@dataclass
class ElderSeat:
    id: str
    character_id: str
    domain: str
    appointed_year: int
    term_years: int
    status: str = "active"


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
class Character:
    id: str
    name: str
    role: str
    age: int = 20
    cultivation: int = 100
    administration: int = 50
    combat: int = 50
    crafting: int = 50
    ambition: int = 50
    traits: list[str] = field(default_factory=list)
    power: dict[str, float] = field(
        default_factory=lambda: {source: 0.0 for source in POWER_SOURCES}
    )
    inventory: dict[str, int] = field(default_factory=dict)
    loyalty: dict[str, int] = field(
        default_factory=lambda: {"sect": 50, "master": 50, "clan": 50, "tan_tu": 50}
    )
    satisfaction: int = 50
    grievance: int = 0
    clan_id: str | None = None
    branch_id: str | None = None
    master_id: str | None = None
    lineage_id: str | None = None
    faction_id: str | None = None
    affiliation: str = "sect"
    tan_tu_id: str | None = None
    party_id: str | None = None
    alive: bool = True
    secluded_until: int | None = None
    memories: list[Memory] = field(default_factory=list)
    legitimacy: dict[str, int] = field(default_factory=dict)
    goals: list[Goal] = field(default_factory=list)
    social_roles: list[SocialRole] = field(default_factory=list)
    reputation: dict[str, dict[str, int]] = field(default_factory=dict)
    titles: list[str] = field(default_factory=list)
    achievements: dict[str, int] = field(default_factory=dict)
    secrets: dict[str, Any] = field(default_factory=dict)
    bloodline: dict[str, int] = field(default_factory=dict)

    def is_active(self, year: int) -> bool:
        return self.alive and (
            self.secluded_until is None or year >= self.secluded_until
        )


@dataclass
class Branch:
    id: str
    name: str
    leader_id: str
    inventory: dict[str, int] = field(
        default_factory=lambda: {"herb": 40, "pill": 0}
    )
    treasury: int = 100
    ledger: list[dict[str, Any]] = field(default_factory=list)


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
class Faction:
    id: str
    name: str
    military: int = 100
    territory_defense: int = 50
    attitude: int = 0
    allied: bool = False
    leader_id: str | None = None
    treasury: int = 100
    ledger: list[dict[str, Any]] = field(default_factory=list)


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


@dataclass
class VassalContract:
    id: str
    patron_id: str
    vassal_type: str
    vassal_id: str
    terms: dict[str, Any] = field(default_factory=dict)
    status: str = "offered"
    start_year: int = 0
    duration_years: int | None = None
    war_consents: dict[str, str] = field(default_factory=dict)


@dataclass
class Clan:
    id: str
    name: str
    leader_id: str
    treasury: int = 100
    inventory: dict[str, int] = field(default_factory=dict)
    vitality: int = 70
    stability: int = 70
    stage: str = "founding"
    heir_id: str | None = None
    ledger: list[dict[str, Any]] = field(default_factory=list)
    family_laws: dict[str, Any] = field(default_factory=dict)


@dataclass
class Marriage:
    id: str
    clan_id: str
    spouse_clan_id: str
    character_id: str
    spouse_id: str
    year: int = 0
    status: str = "active"
    character_consent: bool = False
    spouse_consent: bool = False


@dataclass
class FamilyLink:
    id: str
    clan_id: str
    parent_id: str
    child_id: str
    kind: str = "blood"
    year: int = 0
    active: bool = True


@dataclass
class TanTu:
    id: str
    name: str
    leader_id: str | None = None
    reputation: int = 50


@dataclass
class Contract:
    branch_id: str
    tribute_rate: float = 0.25
    military_obligation: int = 20
    production_obligation: int = 5
    autonomy: float = 0.5


@dataclass
class Sect:
    id: str
    name: str
    master_id: str
    regent_id: str | None = None
    treasury: int = 1000
    policies: dict[str, Any] = field(default_factory=dict)
    ledger: list[dict[str, Any]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    inheritance: dict[str, str] = field(default_factory=dict)
    delegations: dict[str, str] = field(default_factory=dict)
    vitality: int = 70
    stability: int = 70
    stage: str = "founding"
    inventory: dict[str, int] = field(default_factory=dict)
