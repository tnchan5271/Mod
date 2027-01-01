import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    ly = simulation.characters["ly"]
    ly.traits = ["trong_tinh", "ho_doan"]
    ly.grievance = 60
    result = simulation.resolve_conflict("ly", "attack_clan", "defend_clan")
    print(
        json.dumps(
            {
                "decision": result["decision"],
                "scores": result["scores"],
                "loyalty": ly.loyalty,
                "faction_id": ly.faction_id,
                "last_event": simulation.sect.history[-1],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
