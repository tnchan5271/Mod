from __future__ import annotations

from typing import Any

from ..kernel.constants import AUTHORITY_DOMAINS
from ..kernel.math import clamp as _clamp
from .models import Character, ElderSeat, Order


class AuthorityMixin:
    def _validate_policy(self, key: str, value: Any) -> None:
        if key == "tribute_rate_cap":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError("tribute_rate_cap must be a number")
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError("tribute_rate_cap must be between 0 and 1")
        elif key == "production_reserve":
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError("production_reserve must be a non-negative integer")
        elif key == "council_approval_required":
            if not isinstance(value, bool):
                raise ValueError("council_approval_required must be a boolean")
        else:
            raise ValueError(f"Unknown policy: {key}")

    def _apply_policy(self, key: str, value: Any) -> None:
        self.sect.policies[key] = value

    def set_policy(self, key: str, value: Any) -> dict[str, Any]:
        self._validate_policy(key, value)
        requires_vote = (
            key != "council_approval_required"
            and bool(self.sect.policies.get("council_approval_required", False))
        )
        if requires_vote:
            result = self.council_vote(key, value)
            if result["passed"]:
                self._apply_policy(key, value)
                self.record_history(
                    "policy_changed",
                    self.sect.master_id,
                    f"{key} approved by council",
                )
            else:
                self.record_history(
                    "policy_rejected",
                    self.sect.master_id,
                    f"{key} rejected by council",
                )
            return result
        self._apply_policy(key, value)
        self.record_history(
            "policy_changed",
            self.sect.master_id,
            f"{key} set directly",
        )
        return {"passed": True, "support": 100.0, "total": 100.0, "votes": {}}

    def appoint_elder(
        self, character_id: str, domain: str, term_years: int = 10
    ) -> ElderSeat:
        if domain not in AUTHORITY_DOMAINS:
            raise ValueError(f"Unknown authority domain: {domain}")
        character = self._get_active_character(character_id)
        if character.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot hold a sect elder seat")
        if character_id == self.sect.master_id:
            raise ValueError("Sect master does not need an elder seat")
        if (
            not isinstance(term_years, int)
            or isinstance(term_years, bool)
            or term_years <= 0
        ):
            raise ValueError("Elder term must be a positive integer")
        if any(
            seat.character_id == character_id
            and seat.domain == domain
            and seat.status == "active"
            for seat in self.elder_seats.values()
        ):
            raise ValueError("Character already holds this elder seat")
        seat = ElderSeat(
            id=f"elder_seat_{len(self.elder_seats)}",
            character_id=character_id,
            domain=domain,
            appointed_year=self.year,
            term_years=term_years,
        )
        self.elder_seats[seat.id] = seat
        if character.role not in {"master", "branch_leader"}:
            character.role = "elder"
        self.record_history(
            "elder_appointed",
            self.sect.master_id,
            f"{character.name} appointed to {domain}",
        )
        return seat

    def revoke_elder(self, seat_id: str) -> dict[str, Any]:
        seat = self.elder_seats.get(seat_id)
        if seat is None:
            raise KeyError(seat_id)
        if seat.status != "active":
            raise ValueError("Elder seat is not active")
        seat.status = "revoked"
        if self.sect.delegations.get(seat.domain) == seat.character_id:
            self.revoke_authority(seat.domain)
        self.record_history(
            "elder_revoked", seat.character_id, f"{seat.domain} seat revoked"
        )
        return {"status": seat.status, "seat_id": seat_id}

    def update_elder_seats(self) -> None:
        for seat in list(self.elder_seats.values()):
            if seat.status != "active":
                continue
            if self.year < seat.appointed_year + seat.term_years:
                continue
            seat.status = "expired"
            if self.sect.delegations.get(seat.domain) == seat.character_id:
                self.revoke_authority(seat.domain)
            self.record_history(
                "elder_expired", seat.character_id, f"{seat.domain} seat expired"
            )

    def council_members(self, domain: str | None = None) -> list[Character]:
        if not self.elder_seats:
            return [
                character
                for character in self.characters.values()
                if character.is_active(self.year)
                and character.affiliation != "tan_tu"
                and character.role in {"master", "elder", "branch_leader"}
            ]
        member_ids = {
            seat.character_id
            for seat in self.elder_seats.values()
            if seat.status == "active"
            and (domain is None or seat.domain == domain)
        }
        if self.sect.master_id in self.characters:
            member_ids.add(self.sect.master_id)
        return [
            self.characters[member_id]
            for member_id in sorted(member_ids)
            if self.characters[member_id].is_active(self.year)
            and self.characters[member_id].affiliation != "tan_tu"
        ]

    def council_vote(self, key: str, value: Any) -> dict[str, Any]:
        self._validate_policy(key, value)
        issue = (
            "resource_distribution"
            if key in {"tribute_rate_cap", "production_reserve"}
            else "sect_leadership"
        )
        voters = self.council_members(issue)
        votes: dict[str, str] = {}
        support_weight = 0.0
        total_weight = 0.0
        influence = self.influence(issue, include_tan_tu=False)
        for voter in sorted(voters, key=lambda character: character.id):
            weight = max(1.0, self._score(voter, issue) / 10)
            score = (
                50
                + (voter.loyalty.get("sect", 50) - 50) // 2
                + (voter.satisfaction - 50) // 4
                + int(influence.get(voter.id, 0) / 10)
            )
            contract = (
                self.contracts.get(voter.branch_id) if voter.branch_id else None
            )
            if contract is not None and key == "tribute_rate_cap":
                score -= int(
                    max(0.0, contract.tribute_rate - float(value)) * 100
                )
            elif contract is not None and key == "production_reserve":
                score -= int(value) * 2
            vote = "support" if score >= 55 else "oppose"
            votes[voter.id] = vote
            total_weight += weight
            if vote == "support":
                support_weight += weight
        support = (
            round(support_weight / total_weight * 100, 1)
            if total_weight
            else 0.0
        )
        result = {
            "passed": total_weight > 0 and support >= 50.0,
            "support": support,
            "total": round(total_weight, 1),
            "votes": votes,
        }
        self.record_history(
            "council_vote",
            self.sect.master_id,
            f"{key} council support={support}%",
        )
        return result

    def issue_order(
        self,
        issuer_id: str,
        assignee_id: str,
        kind: str,
        target: str,
        required: int = 100,
    ) -> dict[str, Any]:
        issuer = self.characters.get(issuer_id)
        if issuer is None:
            raise KeyError(issuer_id)
        assignee = self.characters.get(assignee_id)
        if assignee is None:
            raise KeyError(assignee_id)
        if not issuer.alive or not issuer.is_active(self.year):
            raise ValueError("Issuer is not active")
        if not assignee.alive or not assignee.is_active(self.year):
            raise ValueError("Assignee is not active")
        if assignee.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot receive sect orders")
        if issuer_id == assignee_id:
            raise ValueError("Cannot assign an order to yourself")
        if kind not in {"produce_pills", "train_troops", "gather_intelligence"}:
            raise ValueError(f"Unknown order kind: {kind}")
        domain = {
            "produce_pills": "production",
            "train_troops": "war",
            "gather_intelligence": "sect_leadership",
        }[kind]
        master = self.characters.get(self.sect.master_id)
        is_regent = (
            issuer_id == self.sect.regent_id
            and master is not None
            and not master.is_active(self.year)
        )
        has_delegation = self.sect.delegations.get(domain) == issuer_id
        if issuer.affiliation == "tan_tu" or (
            issuer_id != self.sect.master_id and not is_regent and not has_delegation
        ):
            raise ValueError("Issuer lacks authority for this order domain")
        if not target:
            raise ValueError("Order target cannot be empty")
        if not isinstance(required, int) or isinstance(required, bool) or required <= 0:
            raise ValueError("Order required progress must be a positive integer")
        if kind == "produce_pills" and target not in self.branches:
            raise KeyError(target)
        if kind == "gather_intelligence":
            if target not in self.characters:
                raise KeyError(target)
            if target == assignee_id:
                raise ValueError("Cannot gather intelligence on yourself")
        score = (
            50
            + (assignee.loyalty.get("master", 50) - 50) // 3
            + (assignee.loyalty.get("sect", 50) - 50) // 4
            + (assignee.satisfaction - 50) // 5
            + assignee.ambition // 10
        )
        if self.sect.delegations.get(domain) == assignee_id:
            score += 10
        score = _clamp(score)
        accepted = score >= 55
        order = Order(
            id=f"order_{assignee_id}_{len(self.orders)}",
            issuer_id=issuer_id,
            assignee_id=assignee_id,
            kind=kind,
            target=target,
            required=required,
            status="active" if accepted else "rejected",
        )
        self.orders[order.id] = order
        result = {
            "accepted": accepted,
            "order_id": order.id,
            "status": order.status,
            "score": score,
        }
        if accepted:
            assignee.grievance = _clamp(assignee.grievance - 3)
            self.record_history(
                "order_issued", issuer_id, f"{assignee.name} accepted {kind}"
            )
        else:
            assignee.grievance = _clamp(assignee.grievance + 5)
            self.record_history(
                "order_rejected", assignee_id, f"{assignee.name} rejected {kind}"
            )
        return result

    def _order_gain(self, assignee: Character, order: Order) -> int:
        if order.kind == "produce_pills":
            gain = max(1, assignee.crafting // 20)
        elif order.kind == "train_troops":
            gain = max(1, assignee.combat // 20)
            if "hieu_chien" in assignee.traits:
                gain += 2
        else:
            gain = max(1, assignee.administration // 2)
        if "can_trong" in assignee.traits:
            gain = max(1, gain - 1)
        return gain

    def delegate_authority(self, domain: str, character_id: str) -> dict[str, Any]:
        if domain not in AUTHORITY_DOMAINS:
            raise ValueError(f"Unknown authority domain: {domain}")
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        if character.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot receive sect authority")
        if self.elder_seats:
            authorized = {
                seat.character_id
                for seat in self.elder_seats.values()
                if seat.status == "active" and seat.domain == domain
            }
            if character_id not in authorized:
                raise ValueError(
                    "Character does not hold an active elder seat for this domain"
                )
        influence = self.influence(domain, include_tan_tu=False)
        score = (
            50
            + (character.loyalty.get("master", 50) - 50) // 3
            + (character.loyalty.get("sect", 50) - 50) // 4
            + (character.satisfaction - 50) // 5
            + int(influence.get(character_id, 0) / 10)
            + character.ambition // 10
        )
        score = _clamp(score)
        accepted = score >= 55
        result = {
            "accepted": accepted,
            "domain": domain,
            "character_id": character_id,
            "score": score,
        }
        if accepted:
            self.sect.delegations[domain] = character_id
            character.power["office"] = character.power.get("office", 0) + 5
            character.grievance = _clamp(character.grievance - 5)
            self.record_history(
                "authority_delegated",
                self.sect.master_id,
                f"{character.name} accepted {domain}",
            )
        else:
            character.grievance = _clamp(character.grievance + 5)
            self.record_history(
                "authority_rejected",
                character_id,
                f"{character.name} rejected {domain}",
            )
        return result

    def revoke_authority(self, domain: str) -> dict[str, Any]:
        if domain not in AUTHORITY_DOMAINS:
            raise ValueError(f"Unknown authority domain: {domain}")
        if domain not in self.sect.delegations:
            raise KeyError(domain)
        character_id = self.sect.delegations.pop(domain)
        character = self.characters.get(character_id)
        if character is not None:
            character.loyalty["master"] = _clamp(
                character.loyalty.get("master", 50) - 5
            )
            character.grievance = _clamp(character.grievance + 10)
        if domain == "sect_leadership" and self.sect.regent_id == character_id:
            self.sect.regent_id = None
        self.record_history(
            "authority_revoked",
            self.sect.master_id,
            f"{domain} authority revoked from {character_id}",
        )
        return {
            "revoked": True,
            "domain": domain,
            "character_id": character_id,
        }

    def seclude(self, character_id: str, years: int) -> None:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive:
            raise ValueError("A dead character cannot seclude")
        if character.secluded_until is not None:
            raise ValueError("Character is already secluded")
        if years <= 0:
            raise ValueError("Seclusion must last at least one year")
        if character_id == self.sect.master_id:
            delegated_id = self.sect.delegations.get("sect_leadership")
            delegated = (
                self.characters.get(delegated_id) if delegated_id else None
            )
            if (
                delegated is not None
                and delegated.is_active(self.year)
                and delegated.id != character_id
            ):
                self.sect.regent_id = delegated.id
            else:
                if delegated_id:
                    self.sect.delegations.pop("sect_leadership", None)
                candidates = [
                    candidate
                    for candidate in self.characters.values()
                    if candidate.id != character_id and candidate.is_active(self.year)
                ]
                if not candidates:
                    raise ValueError("No active regent candidate")
                regent = max(
                    candidates,
                    key=lambda candidate: (
                        self._score(candidate, "sect_leadership"),
                        candidate.id,
                    ),
                )
                self.sect.regent_id = regent.id
        character.secluded_until = self.year + years
        self.record_history(
            "seclusion_start",
            character_id,
            f"Seclusion started; expected return in {years} years",
        )

    def exit_seclusion(self, character_id: str) -> None:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if character.secluded_until is None:
            raise ValueError("Character is not secluded")
        if self.year < character.secluded_until:
            raise ValueError("Seclusion has not ended")
        character.secluded_until = None
        if character_id == self.sect.master_id:
            self.sect.regent_id = None
        self.record_history("seclusion_end", character_id, "Seclusion ended")
