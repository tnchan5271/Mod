import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.characters["nguyen"] = Character(
        id="nguyen",
        name="Nguyên",
        role="tan_tu",
        affiliation="tan_tu",
        cultivation=220,
        power={"cultivation": 220, "relationships": 40},
        loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
    )
    simulation.record_achievement("nguyen", "sword_victories", 3)
    early = simulation.record_favor("ly", "nguyen", "on_rescue", 7)
    early_result = simulation.respond_favor(early.id, "nguyen", "accept")
    change = simulation.record_reputation(
        "nguyen",
        "nghe_danh",
        40,
        scope="world",
        witness_ids=["ly"],
        delay_years=2,
    )
    simulation.run_years(2)
    for scope in ("world", simulation.sect.id, "clan_ly"):
        simulation.record_reputation("nguyen", "uy_tin", 100, scope=scope)
    later = simulation.record_favor("ly", "nguyen", "on_rescue", 7)
    later_result = simulation.respond_favor(later.id, "nguyen", "accept")
    character = simulation.characters["nguyen"]
    print(
        json.dumps(
            {
                "titles": character.titles,
                "early_favor": early_result["status"],
                "world_renown": simulation.reputation_score(
                    "nguyen", "nghe_danh", "world"
                ),
                "sect_renown_after_delay": simulation.reputation_score(
                    "nguyen", "nghe_danh", simulation.sect.id
                ),
                "propagation_status": change.status,
                "attitude": simulation.social_attitude("ly", "nguyen"),
                "later_favor": later_result["status"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
