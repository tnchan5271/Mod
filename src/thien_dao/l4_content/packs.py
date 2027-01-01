from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.constants import FAMILY_LAW_DEFAULTS, REPUTATION_DIMENSIONS


CONTENT_PACKS: dict[str, dict[str, Any]] = {
    "tieu_dao_thien_ha": {
        "name": "Tiêu Dao Thiên Hạ",
        "description": "Cá nhân, tán tu, đồng hành, khế ước và di sản.",
        "recipes": (
            {
                "id": "wanderer_pill",
                "name": "Wanderer Pill",
                "inputs": {"herb": 2},
                "outputs": {"pill": 1},
                "skill": "crafting",
                "required_skill": 10,
                "duration_years": 1,
            },
        ),
        "goals": (
            {"kind": "breakthrough", "target": "next_stage", "required": 100},
            {
                "kind": "create_doctrine",
                "target": "wanderer_doctrine",
                "required": 150,
            },
        ),
        "family_laws": {},
        "events": ({"kind": "world_pulse", "public": True},),
    },
    "immortal_dynasties": {
        "name": "Immortal Dynasties",
        "description": "Gia tộc, huyết mạch, gia pháp và truyền thừa.",
        "recipes": (),
        "goals": (
            {
                "kind": "found_faction",
                "target": "immortal_clan",
                "required": 120,
            },
            {
                "kind": "create_doctrine",
                "target": "dynasty_doctrine",
                "required": 200,
            },
        ),
        "family_laws": dict(FAMILY_LAW_DEFAULTS),
        "events": (
            {"kind": "clan_succession", "public": True},
            {"kind": "lifecycle_changed", "public": True},
        ),
    },
    "living_world": {
        "name": "Living World",
        "description": "Thế giới NPC tự vận hành, tin tức và sự kiện.",
        "recipes": (),
        "goals": (),
        "family_laws": {},
        "events": (
            {"kind": "world_pulse", "public": True},
            {"kind": "shipment_delivered", "public": False},
        ),
        "reputation_dimensions": tuple(REPUTATION_DIMENSIONS),
    },
}


def list_content_packs() -> list[dict[str, str]]:
    return [
        {
            "id": pack_id,
            "name": pack["name"],
            "description": pack["description"],
        }
        for pack_id, pack in CONTENT_PACKS.items()
    ]


def get_content_pack(pack_id: str) -> dict[str, Any]:
    if pack_id not in CONTENT_PACKS:
        raise KeyError(pack_id)
    return deepcopy(CONTENT_PACKS[pack_id])
