from __future__ import annotations


class OrderMixin:
    def update_orders(self) -> None:
        for order in list(self.orders.values()):
            if order.status != "active":
                continue
            assignee = self.characters.get(order.assignee_id)
            if assignee is None or not assignee.is_active(self.year):
                continue
            remaining = order.required - order.progress
            if order.kind == "produce_pills":
                branch = self.branches.get(order.target)
                if branch is None:
                    order.status = "failed"
                    self.record_history(
                        "order_failed", order.issuer_id, f"{order.id} target branch missing"
                    )
                    continue
                herb_count = branch.inventory.get("herb", 0)
                batches = min(
                    herb_count // 2, self._order_gain(assignee, order), remaining
                )
                if batches <= 0:
                    continue
                branch.inventory["herb"] = herb_count - batches * 2
                branch.inventory["pill"] = branch.inventory.get("pill", 0) + batches
                order.progress += batches
            else:
                order.progress += min(remaining, self._order_gain(assignee, order))
            if order.progress < order.required:
                continue
            if order.kind == "train_troops":
                training_cost = max(1, order.required // 10)
                if self.sect.treasury < training_cost:
                    order.status = "failed"
                    self.record_history(
                        "order_failed",
                        order.issuer_id,
                        f"{order.id} lacks training funds",
                    )
                    continue
                self.transact(
                    -training_cost,
                    f"Training {assignee.name}",
                    order.issuer_id,
                )
            order.status = "completed"
            if order.kind == "train_troops":
                assignee.power["military"] = (
                    assignee.power.get("military", 0) + max(1, order.required // 10)
                )
            elif order.kind == "gather_intelligence":
                self.reveal_intelligence(order.issuer_id, order.target)
                self.record_history(
                    "intel_gathered",
                    order.issuer_id,
                    f"{order.issuer_id} gathered intelligence on {order.target}",
                )
            self.record_history(
                "order_completed",
                order.assignee_id,
                f"{assignee.name} completed {order.kind}",
            )
