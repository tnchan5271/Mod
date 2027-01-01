from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.constants import VASSAL_TYPES
from ..kernel.math import clamp as _clamp
from .models import Favor, Marriage, PersonalContract, SocialRole, VassalContract


class ContractMixin:
    def add_social_role(
        self,
        character_id: str,
        kind: str,
        organization_id: str | None = None,
        terms: dict[str, Any] | None = None,
        duration_years: int | None = None,
    ) -> SocialRole:
        character = self._get_active_character(character_id)
        if not isinstance(kind, str) or not kind:
            raise ValueError("Social role kind cannot be empty")
        if terms is not None and not isinstance(terms, dict):
            raise ValueError("Social role terms must be a dictionary")
        if duration_years is not None and (
            not isinstance(duration_years, int)
            or isinstance(duration_years, bool)
            or duration_years <= 0
        ):
            raise ValueError("Social role duration must be a positive integer")
        role = SocialRole(
            id=f"role_{character_id}_{len(character.social_roles)}",
            kind=kind,
            organization_id=organization_id,
            terms=deepcopy(terms or {}),
            since_year=self.year,
            expires_year=(
                self.year + duration_years if duration_years is not None else None
            ),
        )
        character.social_roles.append(role)
        self.record_history(
            "social_role_added", character_id, f"{character.name} gained {kind}"
        )
        return role

    def update_social_roles(self) -> None:
        for character in self.characters.values():
            for role in character.social_roles:
                if (
                    not role.active
                    or role.expires_year is None
                    or self.year < role.expires_year
                ):
                    continue
                role.active = False
                for contract in self.personal_contracts.values():
                    if contract.status == "active" and contract.role_id == role.id:
                        contract.status = "expired"
                self.record_history(
                    "social_role_expired",
                    character.id,
                    f"{character.name} ended {role.kind}",
                )

    def offer_personal_contract(
        self,
        patron_id: str,
        client_id: str,
        kind: str,
        duration_years: int,
        terms: dict[str, Any] | None = None,
    ) -> PersonalContract:
        patron = self._get_active_character(patron_id)
        client = self._get_active_character(client_id)
        if patron_id == client_id:
            raise ValueError("A character cannot contract with themselves")
        if not isinstance(kind, str) or not kind:
            raise ValueError("Personal contract kind cannot be empty")
        if terms is not None and not isinstance(terms, dict):
            raise ValueError("Personal contract terms must be a dictionary")
        if (
            not isinstance(duration_years, int)
            or isinstance(duration_years, bool)
            or duration_years <= 0
        ):
            raise ValueError("Contract duration must be a positive integer")
        contract = PersonalContract(
            id=f"personal_contract_{len(self.personal_contracts)}",
            patron_id=patron_id,
            client_id=client_id,
            kind=kind,
            start_year=self.year,
            duration_years=duration_years,
            terms=deepcopy(terms or {}),
        )
        self.personal_contracts[contract.id] = contract
        self.record_history(
            "personal_contract_offered",
            patron_id,
            f"{patron.name} offered {kind} to {client.name}",
        )
        return contract

    def renegotiate_personal_contract(
        self, contract_id: str, patron_id: str, terms: dict[str, Any]
    ) -> PersonalContract:
        contract = self.personal_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if patron_id != contract.patron_id:
            raise ValueError("Only the patron can renegotiate this contract")
        if contract.status != "offered":
            raise ValueError("Personal contract is not pending")
        if not isinstance(terms, dict) or not terms:
            raise ValueError("Renegotiation terms cannot be empty")
        patron = self._get_active_character(patron_id)
        contract.terms.update(deepcopy(terms))
        self.record_history(
            "personal_contract_renegotiated",
            patron_id,
            f"{patron.name} renegotiated {contract.kind}",
        )
        return contract

    def respond_personal_contract(
        self,
        contract_id: str,
        character_id: str,
        decision: str,
    ) -> dict[str, Any]:
        contract = self.personal_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if character_id != contract.client_id:
            raise ValueError("Only the client can respond to this contract")
        if contract.status != "offered":
            raise ValueError("Personal contract is not pending")
        client = self._get_active_character(character_id)
        if decision not in {"accept", "reject"}:
            raise ValueError("Decision must be accept or reject")
        if decision == "reject":
            contract.status = "rejected"
            self.record_history(
                "personal_contract_rejected",
                character_id,
                f"{client.name} rejected {contract.kind}",
            )
            return {"status": contract.status, "contract_id": contract_id}
        contract.status = "active"
        role = self.add_social_role(
            character_id,
            contract.kind,
            contract.patron_id,
            contract.terms,
            duration_years=contract.duration_years,
        )
        contract.role_id = role.id
        patron = self.characters[contract.patron_id]
        self.record_history(
            "personal_contract_accepted",
            character_id,
            f"{client.name} accepted {contract.kind} from {patron.name}",
        )
        self.record_world_event(
            "personal_contract",
            f"{client.name} accepted {contract.kind} with {patron.name}",
            actor_ids=[contract.patron_id, character_id],
            public=False,
        )
        return {
            "status": contract.status,
            "contract_id": contract_id,
            "role_id": role.id,
        }

    def record_favor(
        self,
        creditor_id: str,
        debtor_id: str,
        kind: str,
        weight: int = 1,
    ) -> Favor:
        creditor = self._get_active_character(creditor_id)
        debtor = self._get_active_character(debtor_id)
        if creditor_id == debtor_id:
            raise ValueError("A character cannot owe a favor to themselves")
        if not isinstance(kind, str) or not kind:
            raise ValueError("Favor kind cannot be empty")
        if not isinstance(weight, int) or isinstance(weight, bool) or weight <= 0:
            raise ValueError("Favor weight must be a positive integer")
        favor = Favor(
            id=f"favor_{len(self.favors)}",
            creditor_id=creditor_id,
            debtor_id=debtor_id,
            kind=kind,
            weight=weight,
            year=self.year,
        )
        self.favors[favor.id] = favor
        self.record_history(
            "favor_recorded",
            creditor_id,
            f"{creditor.name} recorded {kind} favor for {debtor.name}",
        )
        return favor

    def respond_favor(
        self, favor_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        favor = self.favors.get(favor_id)
        if favor is None:
            raise KeyError(favor_id)
        if character_id != favor.debtor_id:
            raise ValueError("Only the debtor can respond to this favor")
        if favor.status != "open":
            raise ValueError("Favor is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        debtor = self._get_active_character(character_id)
        creditor = self.characters.get(favor.creditor_id)
        if creditor is None:
            raise KeyError(favor.creditor_id)
        reason = "accepted" if decision == "accept" else "refused"
        if decision == "accept":
            capacity = (
                debtor.power.get("relationships", 0)
                + debtor.administration // 2
                + (self.social_attitude(favor.creditor_id, debtor.id) - 50) // 5
            )
            if capacity < favor.weight * 10:
                favor.status = "declined"
                decision = "declined"
                reason = "capacity"
                debtor.grievance = _clamp(debtor.grievance + 1)
            else:
                favor.status = "fulfilled"
                debtor.grievance = _clamp(debtor.grievance + favor.weight * 2)
                creditor.satisfaction = _clamp(creditor.satisfaction + 3)
        else:
            favor.status = "declined"
            decision = "declined"
            debtor.grievance = _clamp(debtor.grievance + 1)
        self.record_history(
            f"favor_{favor.status}",
            character_id,
            f"{debtor.name} {decision} {favor.kind} favor",
        )
        return {
            "status": favor.status,
            "decision": decision,
            "reason": reason,
        }

    def marry_clans(
        self,
        clan_id: str,
        character_id: str,
        spouse_clan_id: str,
        spouse_id: str,
    ) -> Marriage:
        clan = self.clans.get(clan_id)
        spouse_clan = self.clans.get(spouse_clan_id)
        if clan is None:
            raise KeyError(clan_id)
        if spouse_clan is None:
            raise KeyError(spouse_clan_id)
        marriage_laws = {
            self.family_law(clan_id, "marriage"),
            self.family_law(spouse_clan_id, "marriage"),
        }
        if clan_id == spouse_clan_id and "clan_only" not in marriage_laws:
            raise ValueError("Clan marriage requires two different clans")
        if clan_id != spouse_clan_id and "clan_only" in marriage_laws:
            raise ValueError("Clan law prohibits inter-clan marriage")
        character = self.characters.get(character_id)
        spouse = self.characters.get(spouse_id)
        if character is None:
            raise KeyError(character_id)
        if spouse is None:
            raise KeyError(spouse_id)
        if not character.is_active(self.year) or not spouse.is_active(self.year):
            raise ValueError("Marriage requires two active characters")
        if character.clan_id != clan_id or spouse.clan_id != spouse_clan_id:
            raise ValueError("Marriage partners must belong to their stated clans")
        if character_id == spouse_id:
            raise ValueError("A character cannot marry themselves")
        if "no_close_relative" in marriage_laws and self.are_relatives(
            character_id, spouse_id
        ):
            raise ValueError("Clan law prohibits marriage between relatives")
        for marriage in self.marriages.values():
            if marriage.status not in {"offered", "active"}:
                continue
            pair = {marriage.character_id, marriage.spouse_id}
            if pair == {character_id, spouse_id}:
                raise ValueError("Marriage already exists")
        marriage = Marriage(
            id=f"marriage_{len(self.marriages)}",
            clan_id=clan_id,
            spouse_clan_id=spouse_clan_id,
            character_id=character_id,
            spouse_id=spouse_id,
            year=self.year,
            status="offered",
        )
        self.marriages[marriage.id] = marriage
        self.record_history(
            "clan_marriage_offered",
            character_id,
            f"{character.name} offered marriage to {spouse.name}",
        )
        return marriage

    def respond_marriage(
        self, marriage_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        marriage = self.marriages.get(marriage_id)
        if marriage is None:
            raise KeyError(marriage_id)
        if marriage.status != "offered":
            raise ValueError("Marriage is not pending")
        if character_id == marriage.character_id:
            consent_field = "character_consent"
        elif character_id == marriage.spouse_id:
            consent_field = "spouse_consent"
        else:
            raise ValueError("Only a marriage partner can respond")
        character = self.characters.get(marriage.character_id)
        spouse = self.characters.get(marriage.spouse_id)
        if (
            character is None
            or spouse is None
            or not character.is_active(self.year)
            or not spouse.is_active(self.year)
        ):
            raise ValueError("Marriage partners must still be active")
        if (
            character.clan_id != marriage.clan_id
            or spouse.clan_id != marriage.spouse_clan_id
        ):
            raise ValueError("Marriage partners must still belong to their clans")
        if decision == "reject":
            decision = "decline"
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        if decision == "decline":
            setattr(marriage, consent_field, False)
            marriage.status = "declined"
            self.record_history(
                "clan_marriage_declined",
                character_id,
                f"{character_id} declined marriage {marriage_id}",
            )
            return {
                "marriage_id": marriage_id,
                "status": marriage.status,
                "character_consent": marriage.character_consent,
                "spouse_consent": marriage.spouse_consent,
            }
        setattr(marriage, consent_field, True)
        if not (marriage.character_consent and marriage.spouse_consent):
            self.record_history(
                "clan_marriage_consent",
                character_id,
                f"{character_id} accepted marriage {marriage_id}",
            )
            return {
                "marriage_id": marriage_id,
                "status": marriage.status,
                "character_consent": marriage.character_consent,
                "spouse_consent": marriage.spouse_consent,
            }
        marriage.status = "active"
        clan = self.clans[marriage.clan_id]
        spouse_clan = self.clans[marriage.spouse_clan_id]
        affected_clans = (
            (clan,) if marriage.clan_id == marriage.spouse_clan_id else (clan, spouse_clan)
        )
        for current in affected_clans:
            current.vitality = _clamp(current.vitality + 2)
            current.stability = _clamp(current.stability + 2)
        self.record_history(
            "clan_marriage",
            marriage.character_id,
            f"{character.name} and {spouse.name} linked {clan.name} and {spouse_clan.name}",
        )
        self.record_world_event(
            "clan_marriage",
            f"{clan.name} và {spouse_clan.name} kết thông gia",
            actor_ids=[marriage.character_id, marriage.spouse_id],
            public=True,
        )
        return {
            "marriage_id": marriage_id,
            "status": marriage.status,
            "character_consent": marriage.character_consent,
            "spouse_consent": marriage.spouse_consent,
        }

    def _validate_contract_changes(self, changes: dict[str, Any]) -> None:
        if not changes:
            raise ValueError("Contract changes cannot be empty")
        for key, value in changes.items():
            if key in {"tribute_rate", "autonomy"}:
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise ValueError(f"{key} must be a number")
                if not 0.0 <= float(value) <= 1.0:
                    raise ValueError(f"{key} must be between 0 and 1")
            elif key in {"military_obligation", "production_obligation"}:
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ValueError(f"{key} must be a non-negative integer")
            else:
                raise ValueError(f"Unknown contract field: {key}")

    def renegotiate_contract(
        self, branch_id: str, changes: dict[str, Any]
    ) -> dict[str, Any]:
        if branch_id not in self.contracts:
            raise KeyError(branch_id)
        self._validate_contract_changes(changes)
        contract = self.contracts[branch_id]
        branch = self.branches[branch_id]
        leader = self.characters.get(branch.leader_id)
        if leader is None or not leader.is_active(self.year):
            raise ValueError("Branch leader is not active")
        score = (
            50
            + (leader.loyalty.get("sect", 50) - 50) // 3
            + (leader.loyalty.get("master", 50) - 50) // 4
            + (leader.satisfaction - 50) // 5
        )
        for key, value in changes.items():
            current = getattr(contract, key)
            if key in {"tribute_rate", "military_obligation", "production_obligation"}:
                if float(value) < float(current):
                    score += 10
                elif float(value) > float(current):
                    score -= 10
            elif key == "autonomy":
                if value > current:
                    score += 10
                elif value < current:
                    score -= 10
        score = _clamp(score)
        accepted = score >= 55
        result = {
            "accepted": accepted,
            "branch_id": branch_id,
            "leader_id": leader.id,
            "score": score,
            "changes": dict(changes),
        }
        if accepted:
            for key, value in changes.items():
                setattr(contract, key, value)
            leader.grievance = _clamp(leader.grievance - 5)
            leader.satisfaction = _clamp(leader.satisfaction + 5)
            self.record_history(
                "contract_renegotiated",
                self.sect.master_id,
                f"{branch.name} accepted contract changes",
            )
        else:
            leader.grievance = _clamp(leader.grievance + 15)
            leader.satisfaction = _clamp(leader.satisfaction - 5)
            self.record_history(
                "contract_rejected",
                leader.id,
                f"{branch.name} rejected contract changes",
            )
        return result

    def _vassal_entity(self, vassal_type: str, vassal_id: str) -> tuple[Any, str]:
        if vassal_type == "branch":
            entity = self.branches.get(vassal_id)
            leader_id = entity.leader_id if entity is not None else None
        elif vassal_type == "clan":
            entity = self.clans.get(vassal_id)
            leader_id = entity.leader_id if entity is not None else None
        elif vassal_type == "faction":
            entity = self.factions.get(vassal_id)
            leader_id = entity.leader_id if entity is not None else None
        elif vassal_type == "character":
            entity = self.characters.get(vassal_id)
            leader_id = entity.id if entity is not None else None
        else:
            raise ValueError(f"Unknown vassal type: {vassal_type}")
        if entity is None:
            raise KeyError(vassal_id)
        if not leader_id:
            raise ValueError(f"Vassal {vassal_id} has no leader")
        return entity, leader_id

    def _normalize_vassal_terms(
        self, terms: dict[str, Any] | None
    ) -> dict[str, Any]:
        if terms is None:
            terms = {}
        if not isinstance(terms, dict):
            raise ValueError("Vassal terms must be a dictionary")
        normalized = {
            "tribute_rate": 0.1,
            "military_obligation": 0,
            "autonomy": 0.5,
            "allow_exit": False,
            **deepcopy(terms),
        }
        tribute = normalized["tribute_rate"]
        autonomy = normalized["autonomy"]
        obligation = normalized["military_obligation"]
        if (
            not isinstance(tribute, (int, float))
            or isinstance(tribute, bool)
            or not 0 <= float(tribute) <= 1
        ):
            raise ValueError("Vassal tribute_rate must be between 0 and 1")
        if (
            not isinstance(autonomy, (int, float))
            or isinstance(autonomy, bool)
            or not 0 <= float(autonomy) <= 1
        ):
            raise ValueError("Vassal autonomy must be between 0 and 1")
        if (
            not isinstance(obligation, int)
            or isinstance(obligation, bool)
            or obligation < 0
        ):
            raise ValueError("Vassal military_obligation must be non-negative")
        if not isinstance(normalized["allow_exit"], bool):
            raise ValueError("Vassal allow_exit must be boolean")
        return normalized

    def offer_vassal_contract(
        self,
        vassal_type: str,
        vassal_id: str,
        terms: dict[str, Any] | None = None,
        duration_years: int | None = None,
    ) -> VassalContract:
        if vassal_type not in VASSAL_TYPES:
            raise ValueError(f"Unknown vassal type: {vassal_type}")
        _, leader_id = self._vassal_entity(vassal_type, vassal_id)
        leader = self.characters.get(leader_id)
        if leader is None or not leader.is_active(self.year):
            raise ValueError("Vassal leader must be active")
        master = self.characters.get(self.sect.master_id)
        if master is None or not master.is_active(self.year):
            raise ValueError("Sect master must be active")
        if duration_years is not None and (
            not isinstance(duration_years, int)
            or isinstance(duration_years, bool)
            or duration_years <= 0
        ):
            raise ValueError("Vassal duration must be a positive integer")
        for contract in self.vassal_contracts.values():
            if (
                contract.vassal_type == vassal_type
                and contract.vassal_id == vassal_id
                and contract.status in {"offered", "active"}
            ):
                raise ValueError("Vassal contract already exists")
        contract = VassalContract(
            id=f"vassal_{len(self.vassal_contracts)}",
            patron_id=self.sect.id,
            vassal_type=vassal_type,
            vassal_id=vassal_id,
            terms=self._normalize_vassal_terms(terms),
            start_year=self.year,
            duration_years=duration_years,
        )
        self.vassal_contracts[contract.id] = contract
        self.record_history(
            "vassal_offered",
            self.sect.master_id,
            f"Offered vassal contract to {vassal_type}:{vassal_id}",
        )
        return contract

    def respond_vassal_contract(
        self, contract_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        contract = self.vassal_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if contract.status != "offered":
            raise ValueError("Vassal contract is not pending")
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        if character_id != leader_id:
            raise ValueError("Only the vassal leader can respond")
        leader = self.characters.get(character_id)
        if leader is None or not leader.is_active(self.year):
            raise ValueError("Vassal leader must be active")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        terms = contract.terms
        score = (
            60
            + (1 - float(terms["tribute_rate"])) * 20
            + float(terms["autonomy"]) * 20
            - terms["military_obligation"] / 5
            + (leader.satisfaction - 50) / 5
        )
        accepted = decision == "accept" and score >= 50
        contract.status = "active" if accepted else "rejected"
        self.record_history(
            f"vassal_{contract.status}",
            character_id,
            f"{leader.name} {contract.status} vassal contract",
        )
        return {
            "contract_id": contract_id,
            "status": contract.status,
            "score": round(score, 1),
        }

    def call_vassal_to_war(
        self, contract_id: str, war_id: str, character_id: str
    ) -> dict[str, Any]:
        contract = self.vassal_contracts.get(contract_id)
        war = self.wars.get(war_id)
        if contract is None:
            raise KeyError(contract_id)
        if war is None:
            raise KeyError(war_id)
        if character_id != self.sect.master_id:
            raise ValueError("Only the sect master can call vassals")
        issuer = self.characters.get(character_id)
        if issuer is None or not issuer.is_active(self.year):
            raise ValueError("Sect master must be active")
        if contract.status != "active" or contract.patron_id != self.sect.id:
            raise ValueError("Vassal contract is not active")
        if war.status != "active" or war.attacker_id != self.sect.id:
            raise ValueError("War is not active for this sect")
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        leader = self.characters.get(leader_id)
        if leader is None or not leader.is_active(self.year):
            raise ValueError("Vassal leader must be active")
        if contract_id in war.vassal_contract_ids:
            raise ValueError("Vassal is already called to war")
        if contract.war_consents.get(war_id) in {"offered", "accepted"}:
            raise ValueError("Vassal war consent is already pending or accepted")
        contract.war_consents[war_id] = "offered"
        self.record_history(
            "vassal_war_offered",
            character_id,
            f"{contract_id} requested for {war.id}",
        )
        return {"war_id": war_id, "contract_id": contract_id, "status": "offered"}

    def respond_vassal_war_call(
        self, contract_id: str, war_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        contract = self.vassal_contracts.get(contract_id)
        war = self.wars.get(war_id)
        if contract is None:
            raise KeyError(contract_id)
        if war is None:
            raise KeyError(war_id)
        if contract.status != "active" or contract.patron_id != self.sect.id:
            raise ValueError("Vassal contract is not active")
        if war.status != "active" or war.attacker_id != self.sect.id:
            raise ValueError("War is not active for this sect")
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        if character_id != leader_id:
            raise ValueError("Only the vassal leader can respond to a war call")
        leader = self.characters.get(character_id)
        if leader is None or not leader.is_active(self.year):
            raise ValueError("Vassal leader must be active")
        if contract.war_consents.get(war_id) != "offered":
            raise ValueError("Vassal war call is not pending")
        if decision == "reject":
            decision = "decline"
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        if decision == "decline":
            contract.war_consents[war_id] = "declined"
            self.record_history(
                "vassal_war_declined",
                character_id,
                f"{contract_id} declined {war.id}",
            )
            return {"war_id": war_id, "contract_id": contract_id, "status": "declined"}
        contract.war_consents[war_id] = "accepted"
        if contract_id not in war.vassal_contract_ids:
            war.vassal_contract_ids.append(contract_id)
        self.record_history(
            "vassal_called_to_war",
            character_id,
            f"{contract_id} accepted {war.id}",
        )
        return {"war_id": war_id, "contract_id": contract_id, "status": "accepted"}

    def terminate_vassal_contract(
        self, contract_id: str, character_id: str
    ) -> dict[str, Any]:
        contract = self.vassal_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if contract.status not in {"offered", "active", "suspended"}:
            raise ValueError("Vassal contract cannot be terminated")
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        if character_id not in {self.sect.master_id, leader_id}:
            raise ValueError("Only patron or vassal leader can terminate")
        if (
            character_id == leader_id
            and not contract.terms["allow_exit"]
            and float(contract.terms["autonomy"]) < 0.7
        ):
            raise ValueError("Vassal contract does not allow exit")
        contract.status = "terminated"
        for war in self.wars.values():
            if contract_id in war.vassal_contract_ids:
                war.vassal_contract_ids.remove(contract_id)
        self.record_history(
            "vassal_terminated", character_id, f"{contract_id} terminated"
        )
        return {"contract_id": contract_id, "status": contract.status}
