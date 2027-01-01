import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    produce_result = simulation.issue_order(
        "player", "ly", "produce_pills", "branch_cloud", required=5
    )
    simulation.update_orders()
    simulation.update_orders()
    train_result = simulation.issue_order(
        "player", "tran", "train_troops", "militia", required=10
    )
    for _ in range(3):
        simulation.update_orders()
    print(
        json.dumps(
            {
                "produce_order": produce_result,
                "train_order": train_result,
                "orders": {
                    order_id: {
                        "kind": order.kind,
                        "status": order.status,
                        "progress": order.progress,
                    }
                    for order_id, order in simulation.orders.items()
                },
                "branch_cloud": simulation.branches["branch_cloud"].inventory,
                "tran_military": simulation.characters["tran"].power["military"],
                "last_events": simulation.sect.history[-4:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
