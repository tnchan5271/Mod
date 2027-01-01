import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    for character_id, name in (("nguyen", "Nguyên"), ("linh", "Linh")):
        simulation.characters[character_id] = Character(
            id=character_id,
            name=name,
            role="tan_tu",
            affiliation="tan_tu",
            power={"cultivation": 85, "relationships": 60, "military": 40},
            loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
        )
    simulation.register_tan_tu("nguyen", "tan_tu_group")
    simulation.register_tan_tu("linh", "tan_tu_group")
    independent = simulation.characters["nguyen"]
    independent.grievance = 100
    simulation.update_politics()
    print(
        json.dumps(
            {
                "group_members": simulation.tan_tu_members("tan_tu_group"),
                "group_war_influence": simulation.tan_tu_influence(
                    "tan_tu_group", "war"
                ),
                "independent_grievance_after_sect_politics": independent.grievance,
                "tan_tu_events": [
                    event
                    for event in simulation.sect.history
                    if event["kind"] == "tan_tu_registered"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
