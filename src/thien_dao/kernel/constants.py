from __future__ import annotations

SCHEMA_VERSION = 2
HISTORY_LIMIT = 500
WORLD_EVENT_LIMIT = 500
TIME_SKIP_THRESHOLD = 100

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
