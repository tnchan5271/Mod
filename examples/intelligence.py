import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    ly = simulation.characters["ly"]
    ly.secrets = {"real_power": 500, "lifespan": 30, "plan": "rebel"}
    before = simulation.observe_character("player", "ly")
    result = simulation.issue_order(
        "player", "tran", "gather_intelligence", "ly", required=5
    )
    simulation.update_orders()
    after = simulation.observe_character("player", "ly")
    print(
        json.dumps(
            {
                "before": before,
                "order": result,
                "after": after,
                "last_events": simulation.sect.history[-3:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
