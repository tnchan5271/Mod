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
        crafting=80,
        inventory={"herb": 20},
        loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
    )
    simulation.register_recipe(
        "recovery",
        "Hồi phục đan",
        {"herb": 2},
        {"pill": 1},
        required_skill=50,
        duration_years=1,
    )
    batch = simulation.start_production(
        "recovery", 2, "nguyen", character_id="nguyen"
    )
    inventory_after_start = dict(simulation.characters["nguyen"].inventory)
    simulation.run_years(2)
    print(
        json.dumps(
            {
                "owner": "nguyen",
                "inventory_after_start": inventory_after_start,
                "batch_status": batch.status,
                "inventory_after_completion": simulation.characters[
                    "nguyen"
                ].inventory,
                "consumed": batch.consumed,
                "produced": batch.produced,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
