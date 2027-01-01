import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    ly = simulation.characters["ly"]
    ly.cultivation = 500
    simulation.add_memory("ly", "betrayal", "Ly Thanh Van bi phan boi", weight=6)
    goal = simulation.add_goal("ly", "breakthrough", "next_realm", required=5)
    simulation.update_goals()
    simulation.update_politics()
    print(
        json.dumps(
            {
                "goal": {
                    "id": goal.id,
                    "kind": goal.kind,
                    "progress": goal.progress,
                    "completed": goal.completed,
                },
                "cultivation": ly.cultivation,
                "power": ly.power,
                "grievance": ly.grievance,
                "memories": [
                    {"kind": memory.kind, "weight": memory.weight}
                    for memory in ly.memories
                ],
                "history_events": len(simulation.sect.history),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
