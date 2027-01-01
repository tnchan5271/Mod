import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.sect.treasury = 0
    simulation.sect.vitality = 10
    simulation.sect.stability = 10
    for character in simulation.characters.values():
        if character.is_active(simulation.year):
            character.grievance = 100
    first = simulation.update_lifecycle()
    second = simulation.update_lifecycle()
    simulation.sect.treasury = 1000
    simulation.sect.vitality = 48
    simulation.sect.stability = 48
    simulation.sect.stage = "collapsed"
    for character in simulation.characters.values():
        if character.is_active(simulation.year):
            character.grievance = 0
    revived = simulation.update_lifecycle()
    print(
        json.dumps(
            {
                "first": first,
                "second": second,
                "revived": revived,
                "final_stage": simulation.sect.stage,
                "lifecycle_events": [
                    event
                    for event in simulation.sect.history
                    if event["kind"] == "lifecycle_changed"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
