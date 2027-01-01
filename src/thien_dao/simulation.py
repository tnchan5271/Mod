from __future__ import annotations

import json
import os
import random
import shutil
import tempfile
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import (
    AFFILIATIONS,
    ARMY_OWNER_TYPES,
    Army,
    AUTHORITY_DOMAINS,
    FAMILY_LAW_DEFAULTS,
    FAMILY_LAW_VALUES,
    ISSUE_WEIGHTS,
    REPUTATION_DIMENSIONS,
    TITLE_REQUIREMENTS,
    LEGITIMACY_WEIGHTS,
    SUCCESSOR_RIGHTS,
    TERRITORY_BUILDING_COSTS,
    TERRITORY_SPECIALIZATIONS,
    VASSAL_TYPES,
    WAR_OBJECTIVES,
    Branch,
    Character,
    Clan,
    Contract,
    CraftRecipe,
    ElderSeat,
    Faction,
    Goal,
    Memory,
    MercenaryContract,
    Marriage,
    Order,
    Party,
    PartyInvitation,
    PartyTask,
    ProductionBatch,
    PersonalContract,
    PersonalLegacy,
    Favor,
    FamilyLink,
    ReputationChange,
    SocialRole,
    Sect,
    Shipment,
    TanTu,
    Territory,
    TradeRoute,
    VassalContract,
    War,
    WorldEvent,
)

SCHEMA_VERSION = 2
HISTORY_LIMIT = 500
WORLD_EVENT_LIMIT = 500
TIME_SKIP_THRESHOLD = 100


def _clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))


def _tupleize(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_tupleize(item) for item in value)
    return value


class Simulation:
    def __init__(self, sect: Sect, seed: int = 1) -> None:
        self.sect = sect
        self.seed = seed
        self.random = random.Random(seed)
        self.year = 0
        self.characters: dict[str, Character] = {}
        self.branches: dict[str, Branch] = {}
        self.clans: dict[str, Clan] = {}
        self.marriages: dict[str, Marriage] = {}
        self.family_links: dict[str, FamilyLink] = {}
        self.tan_tu: dict[str, TanTu] = {}
        self.contracts: dict[str, Contract] = {}
        self.orders: dict[str, Order] = {}
        self.territories: dict[str, Territory] = {}
        self.factions: dict[str, Faction] = {}
        self.wars: dict[str, War] = {}
        self.personal_contracts: dict[str, PersonalContract] = {}
        self.favors: dict[str, Favor] = {}
        self.reputation_changes: dict[str, ReputationChange] = {}
        self.world_events: dict[str, WorldEvent] = {}
        self.world_event_sequence = 0
        self.legacies: dict[str, PersonalLegacy] = {}
        self.parties: dict[str, Party] = {}
        self.party_sequence = 0
        self.party_invitations: dict[str, PartyInvitation] = {}
        self.party_tasks: dict[str, PartyTask] = {}
        self.elder_seats: dict[str, ElderSeat] = {}
        self.craft_recipes: dict[str, CraftRecipe] = {}
        self.production_batches: dict[str, ProductionBatch] = {}
        self.trade_routes: dict[str, TradeRoute] = {}
        self.shipments: dict[str, Shipment] = {}
        self.mercenary_contracts: dict[str, MercenaryContract] = {}
        self.armies: dict[str, Army] = {}
        self.vassal_contracts: dict[str, VassalContract] = {}
        self.intelligence: dict[str, dict[str, dict[str, Any]]] = {}

    def _score(self, character: Character, issue: str) -> float:
        weights = ISSUE_WEIGHTS[issue]
        return sum(
            character.power.get(source, 0.0) * weight
            for source, weight in weights.items()
        )

    def influence(
        self, issue: str, include_tan_tu: bool = True
    ) -> dict[str, float]:
        scores = {
            character.id: self._score(character, issue)
            for character in self.characters.values()
            if character.is_active(self.year)
            and (include_tan_tu or character.affiliation != "tan_tu")
        }
        total = sum(scores.values())
        if total <= 0:
            return {}
        ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return {
            character_id: round(score / total * 100, 2)
            for character_id, score in ordered
        }

    def record_history(self, kind: str, actor_id: str, summary: str) -> None:
        self.sect.history.append(
            {
                "year": self.year,
                "kind": kind,
                "actor_id": actor_id,
                "summary": summary,
            }
        )
        if len(self.sect.history) > HISTORY_LIMIT:
            del self.sect.history[:-HISTORY_LIMIT]

    def _get_active_character(self, character_id: str) -> Character:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        return character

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

    def _character_scopes(self, character: Character) -> set[str]:
        scopes = {"world"}
        if character.affiliation != "tan_tu":
            scopes.add(self.sect.id)
        if character.clan_id:
            scopes.add(character.clan_id)
        if character.faction_id:
            scopes.add(character.faction_id)
        scopes.update(
            role.organization_id
            for role in character.social_roles
            if role.active and role.organization_id is not None
        )
        return scopes

    def _apply_reputation(
        self, character_id: str, dimension: str, amount: int, scope: str
    ) -> None:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if dimension not in REPUTATION_DIMENSIONS:
            raise ValueError(f"Unknown reputation dimension: {dimension}")
        if not scope:
            raise ValueError("Reputation scope cannot be empty")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount == 0:
            raise ValueError("Reputation amount must be a nonzero integer")
        values = character.reputation.setdefault(scope, {})
        values[dimension] = _clamp(values.get(dimension, 0) + amount)

    def record_reputation(
        self,
        character_id: str,
        dimension: str,
        amount: int,
        scope: str = "world",
        witness_ids: list[str] | None = None,
        delay_years: int = 2,
    ) -> ReputationChange:
        character = self._get_active_character(character_id)
        if (
            not isinstance(delay_years, int)
            or isinstance(delay_years, bool)
            or delay_years < 0
        ):
            raise ValueError("Reputation delay must be a non-negative integer")
        witnesses = list(witness_ids or [])
        for witness_id in witnesses:
            if witness_id not in self.characters:
                raise KeyError(witness_id)
        self._apply_reputation(character_id, dimension, amount, scope)
        change = ReputationChange(
            id=f"reputation_{len(self.reputation_changes)}",
            character_id=character_id,
            dimension=dimension,
            amount=amount,
            scope=scope,
            year=self.year,
            deliver_year=self.year + delay_years,
            witness_ids=witnesses,
        )
        self.reputation_changes[change.id] = change
        self.record_history(
            "reputation_changed",
            character_id,
            f"{character.name} gained {amount} {dimension} in {scope}",
        )
        self._update_titles(character)
        return change

    def update_reputation(self) -> None:
        for change in list(self.reputation_changes.values()):
            if change.status != "pending" or self.year < change.deliver_year:
                continue
            character = self.characters.get(change.character_id)
            if character is None:
                change.status = "expired"
                continue
            target_scopes: set[str] = set()
            for witness_id in change.witness_ids:
                witness = self.characters.get(witness_id)
                if witness is None or not witness.is_active(self.year):
                    continue
                target_scopes.update(self._character_scopes(witness))
            target_scopes.discard("world")
            target_scopes.discard(change.scope)
            for scope in sorted(target_scopes):
                amount = int(change.amount / 2)
                if amount == 0:
                    amount = 1 if change.amount > 0 else -1
                self._apply_reputation(
                    change.character_id, change.dimension, amount, scope
                )
            change.status = "spread"
            self.record_history(
                "reputation_spread",
                change.character_id,
                f"{change.dimension} spread to {len(target_scopes)} scopes",
            )
            self._update_titles(character)

    def reputation_score(
        self, character_id: str, dimension: str, scope: str = "world"
    ) -> int:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if dimension not in REPUTATION_DIMENSIONS:
            raise ValueError(f"Unknown reputation dimension: {dimension}")
        return character.reputation.get(scope, {}).get(dimension, 0)

    def record_achievement(
        self, character_id: str, kind: str, amount: int = 1
    ) -> list[str]:
        character = self._get_active_character(character_id)
        if kind not in TITLE_REQUIREMENTS:
            raise ValueError(f"Unknown achievement kind: {kind}")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("Achievement amount must be a positive integer")
        character.achievements[kind] = character.achievements.get(kind, 0) + amount
        self._update_titles(character)
        self.record_history(
            "achievement_recorded",
            character_id,
            f"{character.name} recorded {kind}",
        )
        return list(character.titles)

    def _update_titles(self, character: Character) -> None:
        for kind, (title, threshold) in TITLE_REQUIREMENTS.items():
            if (
                character.achievements.get(kind, 0) >= threshold
                and title not in character.titles
            ):
                character.titles.append(title)
                self.record_history(
                    "title_earned", character.id, f"{character.name} earned {title}"
                )
        if (
            character.cultivation >= 200
            and self.reputation_score(character.id, "uy_danh") <= 10
            and "Vô Danh Ẩn Sĩ" not in character.titles
        ):
            character.titles.append("Vô Danh Ẩn Sĩ")
            self.record_history(
                "title_earned", character.id, f"{character.name} earned Vô Danh Ẩn Sĩ"
            )

    def social_attitude(self, observer_id: str, target_id: str) -> int:
        observer = self.characters.get(observer_id)
        target = self.characters.get(target_id)
        if observer is None:
            raise KeyError(observer_id)
        if target is None:
            raise KeyError(target_id)
        score = 50
        for scope in self._character_scopes(observer):
            score += self.reputation_score(target_id, "uy_tin", scope) // 10
            score -= self.reputation_score(target_id, "hung_danh", scope) // 10
            score += self.reputation_score(target_id, "nghia_danh", scope) // 20
        if "Huyết Thủ Lão Ma" in target.titles:
            score -= 15
        if "Nhất Nặc Thiên Kim" in target.titles:
            score += 5
        if "Hộ Đạo Chân Nhân" in target.titles:
            score += 5
        return _clamp(score)

    def _world_event_id_ceiling(self) -> int:
        numbers = []
        for reference in self.world_events:
            if not isinstance(reference, str) or not reference.startswith("world_event_"):
                continue
            suffix = reference.rsplit("_", 1)[-1]
            if suffix.isdigit():
                numbers.append(int(suffix))
        return max(numbers, default=-1) + 1

    def record_world_event(
        self,
        kind: str,
        summary: str,
        actor_ids: list[str] | None = None,
        public: bool = True,
    ) -> WorldEvent:
        if not isinstance(kind, str) or not kind:
            raise ValueError("World event kind cannot be empty")
        if not isinstance(summary, str) or not summary:
            raise ValueError("World event summary cannot be empty")
        self.world_event_sequence = max(
            self.world_event_sequence, self._world_event_id_ceiling()
        )
        event = WorldEvent(
            id=f"world_event_{self.world_event_sequence}",
            year=self.year,
            kind=kind,
            summary=summary,
            actor_ids=list(actor_ids or []),
            public=public,
        )
        self.world_event_sequence += 1
        self.world_events[event.id] = event
        while len(self.world_events) > WORLD_EVENT_LIMIT:
            del self.world_events[next(iter(self.world_events))]
        return event

    def world_feed(self, character_id: str | None = None) -> list[dict[str, Any]]:
        if character_id is None:
            return [asdict(event) for event in self.world_events.values()]
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        organizations = self._character_scopes(character)
        organizations.discard("world")
        visible = []
        for event in self.world_events.values():
            if (
                event.public
                or character_id in event.actor_ids
                or any(actor in organizations for actor in event.actor_ids)
            ):
                visible.append(asdict(event))
        return visible

    def update_world_events(self) -> None:
        if self.year % 10 != 0:
            return
        active_wars = sum(
            1 for war in self.wars.values() if war.status == "active"
        )
        self.record_world_event(
            "world_pulse",
            f"Năm {self.year}: {self.sect.name} ở giai đoạn {self.sect.stage}; "
            f"{active_wars} chiến tranh đang diễn ra.",
            actor_ids=[self.sect.master_id],
            public=True,
        )

    def leave_legacy(
        self,
        owner_id: str,
        kind: str,
        target_id: str | None = None,
        terms: dict[str, Any] | None = None,
    ) -> PersonalLegacy:
        owner = self.characters.get(owner_id)
        if owner is None:
            raise KeyError(owner_id)
        if not isinstance(kind, str) or not kind:
            raise ValueError("Legacy kind cannot be empty")
        if terms is not None and not isinstance(terms, dict):
            raise ValueError("Legacy terms must be a dictionary")
        if target_id is not None and target_id not in self.characters:
            raise KeyError(target_id)
        legacy = PersonalLegacy(
            id=f"legacy_{len(self.legacies)}",
            owner_id=owner_id,
            kind=kind,
            target_id=target_id,
            terms=deepcopy(terms or {}),
            year=self.year,
        )
        self.legacies[legacy.id] = legacy
        self.record_history(
            "legacy_left", owner_id, f"{owner.name} left {kind} legacy"
        )
        actor_ids = [owner_id] + ([target_id] if target_id else [])
        self.record_world_event(
            "legacy_left",
            f"{owner.name} để lại di sản {kind}",
            actor_ids=actor_ids,
            public=False,
        )
        return legacy

    def claim_legacy(self, legacy_id: str, character_id: str) -> dict[str, Any]:
        legacy = self.legacies.get(legacy_id)
        if legacy is None:
            raise KeyError(legacy_id)
        character = self._get_active_character(character_id)
        if legacy.status != "open":
            raise ValueError("Legacy is not available")
        if legacy.target_id is not None and legacy.target_id != character_id:
            raise ValueError("This legacy has a designated heir")
        owner = self.characters.get(legacy.owner_id)
        if owner is None:
            raise KeyError(legacy.owner_id)
        if owner.alive:
            raise ValueError("Legacy can only be claimed after the owner dies")
        legacy.status = "claimed"
        legacy.claimed_by = character_id
        self.record_history(
            "legacy_claimed",
            character_id,
            f"{character.name} claimed {legacy.kind} legacy",
        )
        self.record_world_event(
            "legacy_claimed",
            f"{character.name} tiếp nhận di sản của {owner.name}",
            actor_ids=[owner.id, character_id],
            public=False,
        )
        return {
            "status": legacy.status,
            "legacy_id": legacy_id,
            "claimed_by": character_id,
        }

    def transact(self, amount: int, description: str, actor_id: str = "system") -> None:
        new_balance = self.sect.treasury + amount
        if new_balance < 0:
            raise ValueError("Insufficient sect treasury")
        self.sect.treasury = new_balance
        self.sect.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": self.sect.treasury,
                "description": description,
            }
        )

    def clan_members(self, clan_id: str) -> list[str]:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.clan_id == clan_id and character.alive
        )

    def _leave_tan_tu_group(self, character: Character) -> None:
        group_id = character.tan_tu_id
        if group_id is None:
            if character.affiliation == "tan_tu":
                character.faction_id = None
            return
        character.tan_tu_id = None
        if character.faction_id == group_id:
            character.faction_id = None
        group = self.tan_tu.get(group_id)
        if group is None or group.leader_id != character.id:
            return
        remaining = sorted(
            candidate.id
            for candidate in self.characters.values()
            if candidate.id != character.id
            and candidate.affiliation == "tan_tu"
            and candidate.tan_tu_id == group_id
            and candidate.is_active(self.year)
        )
        group.leader_id = remaining[0] if remaining else None

    def register_clan_member(self, character_id: str, clan_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.is_active(self.year):
            raise ValueError("Only active characters can join a clan")
        if character.clan_id not in {None, clan_id}:
            raise ValueError("Character already belongs to another clan")
        was_tan_tu = character.affiliation == "tan_tu" or character.tan_tu_id is not None
        already_member = character.clan_id == clan_id
        if was_tan_tu:
            self._leave_tan_tu_group(character)
        character.clan_id = clan_id
        if was_tan_tu:
            character.affiliation = "clan"
            character.faction_id = clan_id
            character.role = (
                "clan_leader" if clan.leader_id == character_id else "clan_member"
            )
        character.loyalty.setdefault("clan", 50)
        if not already_member:
            self.record_history(
                "clan_member_registered",
                character_id,
                f"{character.name} joined {clan.name}",
            )
        return {
            "character_id": character_id,
            "clan_id": clan_id,
            "affiliation": character.affiliation,
            "tan_tu_id": character.tan_tu_id,
            "faction_id": character.faction_id,
        }

    def designate_clan_heir(self, clan_id: str, character_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Clan heir must be active")
        if character.clan_id != clan_id:
            raise ValueError("Clan heir must belong to the clan")
        if character_id == clan.leader_id:
            raise ValueError("Clan leader cannot be their own heir")
        clan.heir_id = character_id
        self.record_history(
            "clan_heir_designated",
            clan.leader_id,
            f"{character.name} designated as heir of {clan.name}",
        )
        return {
            "clan_id": clan_id,
            "heir_id": character_id,
            "legitimacy": round(
                max(
                    self.legitimacy_score(character_id),
                    character.legitimacy.get("huyet_thong", 0),
                    self.bloodline_score(character_id),
                ),
                1,
            ),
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

    def transact_clan(
        self,
        clan_id: str,
        amount: int,
        description: str,
        actor_id: str = "system",
    ) -> None:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        new_balance = clan.treasury + amount
        if new_balance < 0:
            raise ValueError("Insufficient clan treasury")
        clan.treasury = new_balance
        clan.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": clan.treasury,
                "description": description,
            }
        )

    def _select_clan_heir(self, clan: Clan) -> Character:
        law = self.family_law(clan.id, "succession")
        if law in {"designated", "council"}:
            heir = self.characters.get(clan.heir_id or "")
            if heir is None:
                raise ValueError("No designated clan heir")
            return heir
        candidates = [
            character
            for character in self.characters.values()
            if character.clan_id == clan.id
            and character.is_active(self.year)
            and character.id != clan.leader_id
        ]
        if law == "primogeniture":
            descendants = [
                character
                for character in candidates
                if self._family_path(clan.leader_id, character.id)
            ]
            if descendants:
                candidates = descendants
            elif clan.heir_id:
                candidates = [
                    character
                    for character in candidates
                    if character.id == clan.heir_id
                ]
            if not candidates:
                raise ValueError("Primogeniture requires a clan descendant")
            heir = max(
                candidates,
                key=lambda character: (
                    character.age,
                    self.family_generation(character.id),
                    character.id,
                ),
            )
        elif law == "strongest":
            if not candidates:
                raise ValueError("No eligible clan heir")
            heir = max(
                candidates,
                key=lambda character: (
                    character.combat + character.cultivation,
                    character.id,
                ),
            )
        else:
            raise ValueError(f"Unknown clan succession law: {law}")
        clan.heir_id = heir.id
        return heir

    def succeed_clan(self, clan_id: str) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        heir = self._select_clan_heir(clan)
        if not heir.is_active(self.year) or heir.clan_id != clan_id:
            raise ValueError("Clan heir is not active in the clan")
        if heir.id == clan.leader_id:
            raise ValueError("Clan leader is already in power")
        members = [
            character
            for character in self.characters.values()
            if character.clan_id == clan_id
            and character.is_active(self.year)
            and character.id != heir.id
        ]
        support = (
            round(
                sum(character.loyalty.get("clan", 50) for character in members)
                / len(members),
                1,
            )
            if members
            else 100.0
        )
        legitimacy = max(
            self.legitimacy_score(heir.id),
            heir.legitimacy.get("huyet_thong", 0),
            self.bloodline_score(heir.id),
        )
        support_required = (
            60 if self.family_law(clan_id, "succession") == "council" else 50
        )
        completed = (
            legitimacy >= 50
            and clan.stability >= 30
            and support >= support_required
        )
        result = {
            "completed": completed,
            "clan_id": clan_id,
            "heir_id": heir.id,
            "legitimacy": round(legitimacy, 1),
            "clan_support": support,
            "stability": clan.stability,
        }
        if completed:
            previous_leader = self.characters.get(clan.leader_id)
            if previous_leader is not None:
                previous_leader.role = "elder"
            heir.role = "clan_leader"
            clan.leader_id = heir.id
            clan.heir_id = None
            clan.stability = _clamp(clan.stability + 5)
            self.record_history(
                "clan_succession",
                previous_leader.id if previous_leader else heir.id,
                f"{heir.name} succeeded {clan.name}",
            )
            self.record_world_event(
                "clan_succession",
                f"{clan.name} chuyển ngôi cho {heir.name}",
                actor_ids=[heir.id],
                public=True,
            )
        else:
            heir.grievance = _clamp(heir.grievance + 10)
            self.record_history(
                "clan_succession_contested",
                heir.id,
                f"{heir.name} clan succession was contested",
            )
        return result

    def update_clans(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for clan_id in sorted(self.clans):
            clan = self.clans[clan_id]
            members = [
                character
                for character in self.characters.values()
                if character.clan_id == clan_id and character.alive
            ]
            active_marriages = sum(
                1
                for marriage in self.marriages.values()
                if marriage.status == "active"
                and clan_id in {marriage.clan_id, marriage.spouse_clan_id}
            )
            if not members:
                vitality_delta = -4
                stability_delta = -2
            elif clan.treasury < 100:
                vitality_delta = -1
                stability_delta = 0
            else:
                average_loyalty = sum(
                    character.loyalty.get("clan", 50) for character in members
                ) / len(members)
                vitality_delta = 1 + (1 if active_marriages else 0)
                stability_delta = 1 if average_loyalty >= 50 else -1
            clan.vitality = _clamp(clan.vitality + vitality_delta)
            clan.stability = _clamp(clan.stability + stability_delta)
            previous_stage = clan.stage
            if clan.vitality <= 0 or clan.stability <= 0:
                new_stage = "collapsed"
            elif clan.vitality < 30 or clan.stability < 30:
                new_stage = "declining"
            elif clan.vitality >= 80 and clan.stability >= 80:
                new_stage = "prosperous"
            elif (
                previous_stage in {"collapsed", "declining"}
                and clan.vitality >= 50
                and clan.stability >= 50
            ):
                new_stage = "revived"
            elif clan.vitality >= 50 and clan.stability >= 50:
                new_stage = "rising"
            else:
                new_stage = previous_stage
            if new_stage != previous_stage:
                clan.stage = new_stage
                actor_id = clan.leader_id if clan.leader_id in self.characters else "system"
                self.record_history(
                    "clan_lifecycle_changed",
                    actor_id,
                    f"{clan.name}: {previous_stage} -> {new_stage}",
                )
                self.record_world_event(
                    "clan_lifecycle_changed",
                    f"{clan.name}: {previous_stage} -> {new_stage}",
                    actor_ids=[actor_id] if actor_id != "system" else [],
                    public=True,
                )
            result[clan_id] = {
                "stage": clan.stage,
                "vitality": clan.vitality,
                "stability": clan.stability,
                "members": len(members),
                "active_marriages": active_marriages,
                "treasury": clan.treasury,
            }
        return result

    def _family_path(
        self,
        start_id: str,
        target_id: str,
        clan_id: str | None = None,
        seen: set[str] | None = None,
    ) -> bool:
        if start_id == target_id:
            return True
        visited = set(seen or [])
        if start_id in visited:
            return False
        visited.add(start_id)
        for link in self.family_links.values():
            if not link.active or link.parent_id != start_id:
                continue
            if clan_id is not None and link.clan_id != clan_id:
                continue
            if self._family_path(link.child_id, target_id, clan_id, visited):
                return True
        return False

    def record_parent_child(
        self,
        clan_id: str,
        parent_id: str,
        child_id: str,
        kind: str = "blood",
    ) -> FamilyLink:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        parent = self.characters.get(parent_id)
        child = self.characters.get(child_id)
        if parent is None:
            raise KeyError(parent_id)
        if child is None:
            raise KeyError(child_id)
        if parent_id == child_id:
            raise ValueError("A character cannot be their own parent")
        if child.clan_id != clan_id:
            raise ValueError("Child must belong to the stated clan")
        if kind not in {"blood", "adopted"}:
            raise ValueError("Family link kind must be blood or adopted")
        if self._family_path(child_id, parent_id):
            raise ValueError("Family link would create a cycle")
        for link in self.family_links.values():
            if (
                link.active
                and link.clan_id == clan_id
                and link.parent_id == parent_id
                and link.child_id == child_id
                and link.kind == kind
            ):
                raise ValueError("Family link already exists")
        link = FamilyLink(
            id=f"family_link_{len(self.family_links)}",
            clan_id=clan_id,
            parent_id=parent_id,
            child_id=child_id,
            kind=kind,
            year=self.year,
        )
        self.family_links[link.id] = link
        self.record_history(
            "family_link_created",
            child_id,
            f"{parent.name} -> {child.name} ({kind})",
        )
        return link

    def family_ancestors(self, character_id: str) -> list[str]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        found: set[str] = set()
        pending = [character_id]
        while pending:
            current = pending.pop(0)
            for link in self.family_links.values():
                if not link.active or link.child_id != current:
                    continue
                parent_id = link.parent_id
                if parent_id == character_id or parent_id in found:
                    continue
                found.add(parent_id)
                pending.append(parent_id)
        return sorted(found)

    def family_descendants(self, character_id: str) -> list[str]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        found: set[str] = set()
        pending = [character_id]
        while pending:
            current = pending.pop(0)
            for link in self.family_links.values():
                if not link.active or link.parent_id != current:
                    continue
                child_id = link.child_id
                if child_id == character_id or child_id in found:
                    continue
                found.add(child_id)
                pending.append(child_id)
        return sorted(found)

    def family_generation(self, character_id: str) -> int:
        if character_id not in self.characters:
            raise KeyError(character_id)
        memo: dict[str, int] = {}

        def visit(current_id: str, visiting: set[str]) -> int:
            if current_id in memo:
                return memo[current_id]
            if current_id in visiting:
                raise ValueError("Family tree contains a cycle")
            parents = [
                link.parent_id
                for link in self.family_links.values()
                if link.active and link.child_id == current_id
            ]
            if not parents:
                memo[current_id] = 0
                return 0
            next_visiting = visiting | {current_id}
            value = 1 + max(visit(parent_id, next_visiting) for parent_id in parents)
            memo[current_id] = value
            return value

        return visit(character_id, set())

    def bloodline_traits(self, character_id: str) -> dict[str, int]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        memo: dict[str, dict[str, int]] = {}

        def visit(current_id: str, visiting: set[str]) -> dict[str, int]:
            if current_id in memo:
                return deepcopy(memo[current_id])
            if current_id in visiting:
                raise ValueError("Family tree contains a cycle")
            character = self.characters.get(current_id)
            if character is None:
                return {}
            traits = {
                str(trait): max(0, int(value))
                for trait, value in character.bloodline.items()
            }
            next_visiting = visiting | {current_id}
            for link in self.family_links.values():
                if (
                    not link.active
                    or link.kind != "blood"
                    or link.child_id != current_id
                ):
                    continue
                for trait, value in visit(link.parent_id, next_visiting).items():
                    inherited = value // 2
                    if inherited:
                        traits[trait] = min(
                            100, traits.get(trait, 0) + inherited
                        )
            memo[current_id] = traits
            return deepcopy(traits)

        return visit(character_id, set())

    def bloodline_score(self, character_id: str) -> int:
        return min(100, sum(self.bloodline_traits(character_id).values()))

    def family_tree(self, clan_id: str) -> dict[str, Any]:
        if clan_id not in self.clans:
            raise KeyError(clan_id)
        related = {
            character.id
            for character in self.characters.values()
            if character.clan_id == clan_id
        }
        links = [
            link for link in self.family_links.values() if link.clan_id == clan_id
        ]
        for link in links:
            related.update({link.parent_id, link.child_id})
        return {
            "clan_id": clan_id,
            "characters": sorted(related),
            "generations": {
                character_id: self.family_generation(character_id)
                for character_id in sorted(related)
            },
            "bloodlines": {
                character_id: self.bloodline_traits(character_id)
                for character_id in sorted(related)
            },
            "links": [asdict(link) for link in links],
        }

    def are_relatives(self, first_id: str, second_id: str) -> bool:
        if first_id not in self.characters:
            raise KeyError(first_id)
        if second_id not in self.characters:
            raise KeyError(second_id)
        if first_id == second_id:
            return True
        if first_id in self.family_ancestors(second_id):
            return True
        if second_id in self.family_ancestors(first_id):
            return True
        first_parents = {
            link.parent_id
            for link in self.family_links.values()
            if link.active and link.child_id == first_id
        }
        second_parents = {
            link.parent_id
            for link in self.family_links.values()
            if link.active and link.child_id == second_id
        }
        return bool(first_parents & second_parents)

    def set_family_law(
        self,
        clan_id: str,
        kind: str,
        value: str,
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        if kind not in FAMILY_LAW_VALUES:
            raise ValueError(f"Unknown family law: {kind}")
        if value not in FAMILY_LAW_VALUES[kind]:
            raise ValueError(f"Invalid value for family law {kind}: {value}")
        actor = self.characters.get(actor_id or clan.leader_id)
        if actor is None:
            raise KeyError(actor_id or clan.leader_id)
        if not actor.is_active(self.year) or actor.id != clan.leader_id:
            raise ValueError("Only the active clan leader can change family law")
        clan.family_laws[kind] = value
        self.record_history(
            "family_law_changed",
            actor.id,
            f"{clan.name} {kind}={value}",
        )
        self.record_world_event(
            "family_law_changed",
            f"{clan.name} đổi gia pháp {kind}: {value}",
            actor_ids=[actor.id],
            public=False,
        )
        return {"clan_id": clan_id, "kind": kind, "value": value}

    def family_law(self, clan_id: str, kind: str) -> str:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        if kind not in FAMILY_LAW_DEFAULTS:
            raise ValueError(f"Unknown family law: {kind}")
        return str(clan.family_laws.get(kind, FAMILY_LAW_DEFAULTS[kind]))

    def judge_clan_member(
        self,
        clan_id: str,
        character_id: str,
        decision: str,
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        target = self.characters.get(character_id)
        if target is None:
            raise KeyError(character_id)
        if target.clan_id != clan_id:
            raise ValueError("Target must belong to the clan")
        if decision not in {"punish", "pardon"}:
            raise ValueError("Decision must be punish or pardon")
        law = self.family_law(clan_id, "discipline")
        if law == "pardon" and decision != "pardon":
            raise ValueError("Clan law requires pardon")
        actor = self.characters.get(actor_id or clan.leader_id)
        if actor is None or not actor.is_active(self.year):
            raise ValueError("Judging authority is not active")
        if law == "sect":
            if actor.id != self.sect.master_id:
                raise ValueError("Sect law requires the sect master")
        elif actor.id != clan.leader_id:
            raise ValueError("Only the clan leader can judge this member")
        if decision == "punish":
            target.grievance = _clamp(target.grievance + 20)
            target.loyalty["clan"] = _clamp(target.loyalty.get("clan", 50) - 10)
        else:
            target.grievance = max(0, target.grievance - 20)
        self.record_history(
            "clan_discipline",
            actor.id,
            f"{target.name} {decision} under {law} law",
        )
        return {
            "clan_id": clan_id,
            "character_id": character_id,
            "decision": decision,
            "grievance": target.grievance,
        }

    def _transfer_clan_assets(
        self,
        clan: Clan,
        character: Character,
        amount: int,
        items: dict[str, int],
    ) -> None:
        if amount < 0 or clan.treasury < amount:
            raise ValueError("Insufficient clan treasury")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count < 0
                or clan.inventory.get(item, 0) < count
            ):
                raise ValueError(f"Invalid clan inventory transfer: {item}")
        clan.treasury -= amount
        character.inventory["linh_thach"] = (
            character.inventory.get("linh_thach", 0) + amount
        )
        clan.ledger.append(
            {
                "year": self.year,
                "actor_id": character.id,
                "amount": -amount,
                "balance": clan.treasury,
                "description": f"Inheritance to {character.name}",
            }
        )
        for item, count in items.items():
            if count == 0:
                continue
            clan.inventory[item] -= count
            if clan.inventory[item] == 0:
                del clan.inventory[item]
            character.inventory[item] = (
                character.inventory.get(item, 0) + count
            )

    def distribute_clan_estate(
        self, clan_id: str, recipient_id: str | None = None
    ) -> dict[str, Any]:
        clan = self.clans.get(clan_id)
        if clan is None:
            raise KeyError(clan_id)
        law = self.family_law(clan_id, "inheritance")
        if law == "equal":
            if recipient_id is not None:
                raise ValueError("Equal inheritance chooses recipients automatically")
            recipients = [
                character
                for character in self.characters.values()
                if character.clan_id == clan_id and character.is_active(self.year)
            ]
            if not recipients:
                raise ValueError("No active clan members to inherit")
            treasury_share = clan.treasury // len(recipients)
            item_shares = {
                item: count // len(recipients)
                for item, count in clan.inventory.items()
            }
            for recipient in recipients:
                self._transfer_clan_assets(
                    clan, recipient, treasury_share, item_shares
                )
            self.record_history(
                "clan_estate_distributed",
                clan.leader_id,
                f"{clan.name} distributed estate equally",
            )
            return {
                "law": law,
                "recipients": [character.id for character in recipients],
                "remaining_treasury": clan.treasury,
                "remaining_inventory": deepcopy(clan.inventory),
            }
        recipient = self.characters.get(recipient_id or clan.heir_id or "")
        if recipient is None and law == "leader":
            recipient = self.characters.get(clan.leader_id)
        if recipient is None:
            raise ValueError("No eligible estate recipient")
        if not recipient.is_active(self.year) or recipient.clan_id != clan_id:
            raise ValueError("Estate recipient must be an active clan member")
        if law == "leader" and recipient.id != clan.leader_id:
            raise ValueError("Leader law requires the current clan leader")
        if law == "primogeniture" and not (
            recipient.id == clan.heir_id
            or self._family_path(clan.leader_id, recipient.id)
        ):
            raise ValueError("Primogeniture requires a descendant or designated heir")
        items = deepcopy(clan.inventory)
        amount = clan.treasury
        self._transfer_clan_assets(clan, recipient, amount, items)
        self.record_history(
            "clan_estate_distributed",
            recipient.id,
            f"{clan.name} transferred estate to {recipient.name}",
        )
        return {
            "law": law,
            "recipient_id": recipient.id,
            "treasury_transferred": amount,
            "items_transferred": items,
            "remaining_treasury": clan.treasury,
        }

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

    def register_disciple(self, master_id: str, disciple_id: str) -> dict[str, Any]:
        master = self.characters.get(master_id)
        if master is None:
            raise KeyError(master_id)
        disciple = self.characters.get(disciple_id)
        if disciple is None:
            raise KeyError(disciple_id)
        if master_id == disciple_id:
            raise ValueError("Master cannot be disciple of themselves")
        if not master.alive or not master.is_active(self.year):
            raise ValueError("Master is not active")
        if not disciple.alive:
            raise ValueError("Disciple is dead")
        if disciple.master_id is not None and disciple.master_id != master_id:
            raise ValueError("Disciple already has a different master")
        if master.lineage_id is None:
            master.lineage_id = master.id
        disciple.master_id = master_id
        disciple.lineage_id = master.lineage_id
        self.record_history(
            "disciple_registered",
            master_id,
            f"{disciple.name} joined lineage of {master.name}",
        )
        return {
            "master_id": master_id,
            "disciple_id": disciple_id,
            "lineage_id": disciple.lineage_id,
        }

    def register_tan_tu(
        self, character_id: str, group_id: str | None = None
    ) -> dict[str, Any]:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        if character.affiliation not in AFFILIATIONS:
            raise ValueError(f"Unknown affiliation: {character.affiliation}")
        if character_id == self.sect.master_id:
            raise ValueError("Sect master cannot become tan tu")
        if character.master_id is not None or character.branch_id is not None:
            raise ValueError("Character must leave sect before becoming tan tu")
        if character.clan_id is not None:
            raise ValueError("Character must leave clan before becoming tan tu")
        group_id = group_id or f"tan_tu_{character_id}"
        group = self.tan_tu.get(group_id)
        if group is None:
            group = TanTu(
                id=group_id,
                name=f"Tán tu {character.name}",
                leader_id=character_id,
            )
            self.tan_tu[group_id] = group
        elif group.leader_id is None:
            group.leader_id = character_id
        character.affiliation = "tan_tu"
        character.tan_tu_id = group_id
        character.role = "tan_tu"
        character.faction_id = group_id
        character.loyalty["tan_tu"] = _clamp(
            character.loyalty.get("tan_tu", 50) + 10
        )
        self.record_history(
            "tan_tu_registered",
            character_id,
            f"{character.name} joined {group.name}",
        )
        return {
            "character_id": character_id,
            "affiliation": character.affiliation,
            "tan_tu_id": group_id,
            "leader_id": group.leader_id,
        }

    def tan_tu_members(self, group_id: str) -> list[str]:
        if group_id not in self.tan_tu:
            raise KeyError(group_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.affiliation == "tan_tu"
            and character.tan_tu_id == group_id
            and character.alive
        )

    def tan_tu_influence(self, group_id: str, issue: str) -> float:
        members = set(self.tan_tu_members(group_id))
        influence = self.influence(issue)
        return round(
            sum(influence.get(member_id, 0.0) for member_id in members), 2
        )

    def _party_id_ceiling(self) -> int:
        references = list(self.parties)
        references.extend(
            invitation.party_id for invitation in self.party_invitations.values()
        )
        references.extend(task.party_id for task in self.party_tasks.values())
        references.extend(
            character.party_id
            for character in self.characters.values()
            if character.party_id is not None
        )
        numbers = []
        for reference in references:
            if not isinstance(reference, str) or not reference.startswith("party_"):
                continue
            suffix = reference.rsplit("_", 1)[-1]
            if suffix.isdigit():
                numbers.append(int(suffix))
        return max(numbers, default=-1) + 1

    def create_party(self, leader_id: str, name: str) -> Party:
        leader = self._get_active_character(leader_id)
        if not isinstance(name, str) or not name:
            raise ValueError("Party name cannot be empty")
        if leader.party_id is not None:
            raise ValueError("Leader is already in a party")
        self.party_sequence = max(self.party_sequence, self._party_id_ceiling())
        party_id = f"party_{self.party_sequence}"
        self.party_sequence += 1
        party = Party(
            id=party_id,
            name=name,
            leader_id=leader_id,
            member_ids=[leader_id],
            created_year=self.year,
        )
        self.parties[party.id] = party
        leader.party_id = party.id
        self.record_history(
            "party_created", leader_id, f"{leader.name} created {name}"
        )
        return party

    def invite_to_party(self, party_id: str, character_id: str) -> PartyInvitation:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        invitee = self._get_active_character(character_id)
        if invitee.party_id is not None:
            raise ValueError("Character is already in a party")
        if character_id in party.member_ids:
            raise ValueError("Character is already a party member")
        if any(
            invitation.party_id == party_id
            and invitation.invitee_id == character_id
            and invitation.status == "pending"
            for invitation in self.party_invitations.values()
        ):
            raise ValueError("Invitation is already pending")
        invitation = PartyInvitation(
            id=f"party_invitation_{len(self.party_invitations)}",
            party_id=party_id,
            invitee_id=character_id,
            year=self.year,
        )
        self.party_invitations[invitation.id] = invitation
        self.record_history(
            "party_invitation_sent",
            party.leader_id,
            f"{party.name} invited {invitee.name}",
        )
        return invitation

    def respond_party_invitation(
        self, invitation_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        invitation = self.party_invitations.get(invitation_id)
        if invitation is None:
            raise KeyError(invitation_id)
        if character_id != invitation.invitee_id:
            raise ValueError("Only the invitee can respond")
        if invitation.status != "pending":
            raise ValueError("Invitation is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        invitee = self._get_active_character(character_id)
        party = self.parties.get(invitation.party_id)
        if party is None:
            raise KeyError(invitation.party_id)
        if decision == "accept":
            if invitee.party_id is not None:
                raise ValueError("Character is already in a party")
            party.member_ids.append(character_id)
            invitee.party_id = party.id
            invitation.status = "accepted"
        else:
            invitation.status = "declined"
        self.record_history(
            f"party_invitation_{invitation.status}",
            character_id,
            f"{invitee.name} {decision} party invitation",
        )
        return {"status": invitation.status, "party_id": party.id}

    def leave_party(self, party_id: str, character_id: str) -> dict[str, Any]:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if character.party_id != party_id:
            raise ValueError("Character is not a member of this party")
        party.member_ids = [
            member_id for member_id in party.member_ids if member_id != character_id
        ]
        character.party_id = None
        for task in self.party_tasks.values():
            if task.party_id != party_id:
                continue
            task.accepted_by = [
                member_id
                for member_id in task.accepted_by
                if member_id != character_id
            ]
            task.declined_by = [
                member_id
                for member_id in task.declined_by
                if member_id != character_id
            ]
        if party.leader_id == character_id:
            if party.member_ids:
                party.leader_id = sorted(party.member_ids)[0]
                self.record_history(
                    "party_leader_changed",
                    party.leader_id,
                    f"{party.name} changed leader to {party.leader_id}",
                )
            else:
                for invitation in self.party_invitations.values():
                    if (
                        invitation.party_id == party_id
                        and invitation.status == "pending"
                    ):
                        invitation.status = "cancelled"
                for task in self.party_tasks.values():
                    if task.party_id == party_id and task.status in {"open", "active"}:
                        task.status = "cancelled"
                self.parties.pop(party_id)
                self.record_history(
                    "party_disbanded", character_id, f"{party.name} was disbanded"
                )
                return {
                    "party_id": party_id,
                    "disbanded": True,
                    "leader_id": None,
                }
        self.record_history(
            "party_left", character_id, f"{character.name} left {party.name}"
        )
        return {
            "party_id": party_id,
            "disbanded": False,
            "leader_id": party.leader_id,
        }

    def party_members(self, party_id: str) -> list[str]:
        if party_id not in self.parties:
            raise KeyError(party_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.party_id == party_id and character.alive
        )

    def create_party_task(
        self, party_id: str, kind: str, target: str, required: int = 100
    ) -> PartyTask:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        if not isinstance(kind, str) or not kind:
            raise ValueError("Party task kind cannot be empty")
        if not isinstance(target, str) or not target:
            raise ValueError("Party task target cannot be empty")
        if not isinstance(required, int) or isinstance(required, bool) or required <= 0:
            raise ValueError("Party task required progress must be positive")
        task = PartyTask(
            id=f"party_task_{len(self.party_tasks)}",
            party_id=party_id,
            kind=kind,
            target=target,
            required=required,
        )
        self.party_tasks[task.id] = task
        self.record_history(
            "party_task_created",
            party.leader_id,
            f"{party.name} created {kind} task",
        )
        return task

    def respond_party_task(
        self, task_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        task = self.party_tasks.get(task_id)
        if task is None:
            raise KeyError(task_id)
        party = self.parties.get(task.party_id)
        if party is None:
            raise KeyError(task.party_id)
        character = self._get_active_character(character_id)
        if character.party_id != task.party_id:
            raise ValueError("Only party members can respond to this task")
        if task.status not in {"open", "active"}:
            raise ValueError("Party task is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        if decision == "accept":
            if character_id not in task.accepted_by:
                task.accepted_by.append(character_id)
            task.declined_by = [
                member_id
                for member_id in task.declined_by
                if member_id != character_id
            ]
            if task.status == "open":
                task.status = "active"
        else:
            if character_id not in task.declined_by:
                task.declined_by.append(character_id)
            task.accepted_by = [
                member_id
                for member_id in task.accepted_by
                if member_id != character_id
            ]
            if not task.accepted_by and all(
                member_id in task.declined_by for member_id in party.member_ids
            ):
                task.status = "declined"
        self.record_history(
            "party_task_accepted" if decision == "accept" else "party_task_declined",
            character_id,
            f"{character.name} {decision} {task.kind} task",
        )
        return {
            "status": task.status,
            "accepted_by": list(task.accepted_by),
            "declined_by": list(task.declined_by),
        }

    def update_party_tasks(self) -> None:
        for task in list(self.party_tasks.values()):
            if task.status not in {"open", "active"}:
                continue
            party = self.parties.get(task.party_id)
            if party is None:
                task.status = "cancelled"
                continue
            if task.status == "active" and not task.accepted_by:
                task.status = "open"
            if task.status != "active":
                continue
            members = [
                self.characters[member_id]
                for member_id in task.accepted_by
                if member_id in self.characters
                and self.characters[member_id].party_id == task.party_id
                and self.characters[member_id].is_active(self.year)
            ]
            if not members:
                task.status = "open"
                continue
            gain = sum(
                max(
                    1,
                    member.combat // 20
                    + member.crafting // 20
                    + member.administration // 20,
                )
                for member in members
            )
            task.progress = min(task.required, task.progress + gain)
            if task.progress >= task.required:
                task.status = "completed"
                self.record_history(
                    "party_task_completed",
                    party.leader_id,
                    f"{party.name} completed {task.kind}",
                )
                self.record_world_event(
                    "party_task_completed",
                    f"{party.name} completed {task.kind}",
                    actor_ids=list(task.accepted_by),
                    public=False,
                )

    def patron_contracts(self, character_id: str) -> list[dict[str, Any]]:
        if character_id not in self.characters:
            raise KeyError(character_id)
        return [
            asdict(contract)
            for contract in self.personal_contracts.values()
            if contract.client_id == character_id and contract.status == "active"
        ]

    def patron_influence(self, character_id: str, issue: str) -> float:
        if character_id not in self.characters:
            raise KeyError(character_id)
        patrons = {
            contract.patron_id
            for contract in self.personal_contracts.values()
            if contract.client_id == character_id and contract.status == "active"
        }
        influence = self.influence(issue)
        return round(
            sum(influence.get(patron_id, 0.0) for patron_id in patrons), 2
        )

    def lineage_members(self, lineage_id: str) -> list[str]:
        return sorted(
            character.id
            for character in self.characters.values()
            if character.lineage_id == lineage_id and character.alive
        )

    def lineage_influence(self, lineage_id: str, issue: str) -> float:
        members = set(self.lineage_members(lineage_id))
        influence = self.influence(issue)
        return round(
            sum(influence.get(member_id, 0.0) for member_id in members), 2
        )

    def legitimacy_score(self, character_id: str) -> float:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        total_weight = sum(LEGITIMACY_WEIGHTS.values())
        score = sum(
            character.legitimacy.get(source, 0) * weight
            for source, weight in LEGITIMACY_WEIGHTS.items()
        ) / total_weight
        if character.master_id and character.lineage_id:
            master = self.characters.get(character.master_id)
            if master is not None and master.lineage_id == character.lineage_id:
                score += 10
        return min(100, score)

    def assign_inheritance(self, heirs: dict[str, str]) -> dict[str, str]:
        if not heirs:
            raise ValueError("Inheritance cannot be empty")
        unknown = set(heirs) - set(SUCCESSOR_RIGHTS)
        if unknown:
            raise ValueError(f"Unknown successor rights: {sorted(unknown)}")
        for heir_id in heirs.values():
            heir = self.characters.get(heir_id)
            if heir is None:
                raise KeyError(heir_id)
            if not heir.alive:
                raise ValueError("Dead characters cannot inherit")
        self.sect.inheritance.update(heirs)
        self.record_history(
            "inheritance_assigned",
            self.sect.master_id,
            f"{len(heirs)} inheritance rights assigned",
        )
        return dict(self.sect.inheritance)

    def succeed(self, heir_id: str) -> dict[str, Any]:
        heir = self.characters.get(heir_id)
        if heir is None:
            raise KeyError(heir_id)
        if not heir.alive:
            raise ValueError("Dead characters cannot succeed")
        if not heir.is_active(self.year):
            raise ValueError("Heir is not active")
        if heir.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot succeed to sect leadership")
        if heir_id == self.sect.master_id:
            raise ValueError("Heir is already master")
        legitimacy = self.legitimacy_score(heir_id)
        voters = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.id != heir_id
            and character.affiliation != "tan_tu"
            and character.role in {"elder", "branch_leader"}
        ]
        votes: dict[str, str] = {}
        support_weight = 0.0
        total_weight = 0.0
        for voter in sorted(voters, key=lambda character: character.id):
            weight = max(1.0, self._score(voter, "sect_leadership") / 10)
            score = (
                30
                + legitimacy * 0.5
                + voter.loyalty.get("sect", 50) * 0.2
                + heir.legitimacy.get("truong_lao", 0) * 0.2
            )
            vote = "support" if score >= 60 else "oppose"
            votes[voter.id] = vote
            total_weight += weight
            if vote == "support":
                support_weight += weight
        support = (
            round(support_weight / total_weight * 100, 1)
            if total_weight
            else 0.0
        )
        completed = legitimacy >= 50 and support >= 50
        result = {
            "completed": completed,
            "heir_id": heir_id,
            "legitimacy": round(legitimacy, 1),
            "council_support": support,
            "votes": votes,
        }
        if completed:
            previous_master = self.sect.master_id
            previous_character = self.characters.get(previous_master)
            if previous_character is not None:
                previous_character.role = "elder"
            heir.role = "master"
            self.sect.master_id = heir_id
            self.sect.regent_id = None
            self.sect.inheritance["chinh_quyen"] = heir_id
            self.record_history(
                "succession",
                previous_master,
                f"{heir.name} succeeded with legitimacy={result['legitimacy']}",
            )
        else:
            heir.grievance = _clamp(heir.grievance + 10)
            self.record_history(
                "succession_contested",
                heir_id,
                f"{heir.name} succession was contested",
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

    def reveal_intelligence(
        self, observer_id: str, target_id: str
    ) -> dict[str, Any]:
        observer = self.characters.get(observer_id)
        if observer is None:
            raise KeyError(observer_id)
        target = self.characters.get(target_id)
        if target is None:
            raise KeyError(target_id)
        confidence = _clamp(30 + observer.administration // 2)
        info = {
            "year": self.year,
            "confidence": confidence,
            "secrets": deepcopy(target.secrets),
        }
        self.intelligence.setdefault(observer_id, {})[target_id] = info
        return deepcopy(info)

    def observe_character(self, observer_id: str, target_id: str) -> dict[str, Any]:
        observer = self.characters.get(observer_id)
        if observer is None:
            raise KeyError(observer_id)
        target = self.characters.get(target_id)
        if target is None:
            raise KeyError(target_id)
        result = {
            "id": target.id,
            "name": target.name,
            "role": target.role,
            "cultivation": target.cultivation,
            "age": target.age,
            "alive": target.alive,
            "intel": {"confidence": 0, "secrets": {}},
        }
        intel = self.intelligence.get(observer_id, {}).get(target_id)
        if intel is not None:
            result["intel"] = deepcopy(intel)
        return result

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

    def build_territory(self, territory_id: str, building: str) -> dict[str, Any]:
        if territory_id not in self.territories:
            raise KeyError(territory_id)
        if building not in TERRITORY_BUILDING_COSTS:
            raise ValueError(f"Unknown territory building: {building}")
        territory = self.territories[territory_id]
        cost = TERRITORY_BUILDING_COSTS[building]
        if self.sect.treasury < cost:
            raise ValueError("Insufficient sect treasury")
        self.transact(-cost, f"{territory.name} built {building}", self.sect.master_id)
        territory.buildings[building] = territory.buildings.get(building, 0) + 1
        if building == "linh_dien":
            territory.prosperity = _clamp(territory.prosperity + 5)
        elif building == "dan_cac":
            territory.prosperity = _clamp(territory.prosperity + 3)
        elif building == "ho_son_dai_tran":
            territory.defense = _clamp(territory.defense + 10)
        self.record_history(
            "territory_built",
            self.sect.master_id,
            f"{territory.name} built {building}",
        )
        return {"built": building, "cost": cost, "territory_id": territory_id}

    def specialize_territory(
        self, territory_id: str, specialization: str
    ) -> dict[str, Any]:
        if territory_id not in self.territories:
            raise KeyError(territory_id)
        if specialization not in TERRITORY_SPECIALIZATIONS:
            raise ValueError(f"Unknown territory specialization: {specialization}")
        territory = self.territories[territory_id]
        territory.specialization = specialization
        self.record_history(
            "territory_specialized",
            self.sect.master_id,
            f"{territory.name} specialized {specialization}",
        )
        return {"specialization": specialization, "territory_id": territory_id}

    def update_territories(self) -> None:
        for territory in list(self.territories.values()):
            branch = self.branches.get(territory.branch_id)
            if branch is None:
                continue
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year):
                continue
            production = (
                max(1, territory.fertility // 10)
                + territory.buildings.get("linh_dien", 0) * 2
            )
            if territory.specialization == "herb_farm":
                production += max(1, production // 2)
            branch.inventory["herb"] = branch.inventory.get("herb", 0) + production
            previous_fertility = territory.fertility
            territory.fertility = max(
                0, territory.fertility - max(1, production // 20)
            )
            if previous_fertility >= 20 and territory.fertility < 20:
                self.record_history(
                    "territory_depleted",
                    self.sect.master_id,
                    f"{territory.name} fertility depleted",
                )
            if territory.specialization == "trade":
                territory.prosperity = _clamp(territory.prosperity + 2)
                if branch.inventory.get("herb", 0) > 0 and self.sect.treasury >= 2:
                    self._sell_branch_goods(branch, {"herb": 1}, 2, leader.id)
            elif territory.specialization == "military":
                territory.defense = _clamp(territory.defense + 1)
            elif (
                territory.specialization == "alchemy"
                and territory.buildings.get("dan_cac", 0) > 0
            ):
                territory.prosperity = _clamp(territory.prosperity + 1)

    def send_gift(self, faction_id: str, amount: int) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("Gift amount must be a positive integer")
        if self.sect.treasury < amount:
            raise ValueError("Insufficient sect treasury")
        self.transact(-amount, f"Gift to {faction.name}", self.sect.master_id)
        faction.treasury += amount
        faction.ledger.append(
            {
                "year": self.year,
                "actor_id": self.sect.master_id,
                "amount": amount,
                "balance": faction.treasury,
                "description": f"Gift from {self.sect.name}",
            }
        )
        faction.attitude = _clamp(faction.attitude + max(1, amount // 10))
        self.record_history(
            "diplomatic_gift",
            self.sect.master_id,
            f"Gift sent to {faction.name}",
        )
        return {
            "faction_id": faction_id,
            "amount": amount,
            "attitude": faction.attitude,
        }

    def sign_peace(self, war_id: str) -> dict[str, Any]:
        if war_id not in self.wars:
            raise KeyError(war_id)
        war = self.wars[war_id]
        if war.status != "active":
            raise ValueError("War is not active")
        faction = self.factions.get(war.defender_id)
        if faction is None:
            raise KeyError(war.defender_id)
        accepted = faction.attitude >= 20
        if accepted:
            war.status = "peace"
            self.record_history(
                "war_peace",
                self.sect.master_id,
                f"Peace signed with {faction.name}",
            )
        else:
            self.record_history(
                "peace_rejected",
                self.sect.master_id,
                f"Peace rejected by {faction.name}",
            )
        return {
            "accepted": accepted,
            "war_id": war_id,
            "attitude": faction.attitude,
            "status": war.status,
        }

    def form_alliance(self, faction_id: str) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if faction.allied:
            return {
                "accepted": True,
                "faction_id": faction_id,
                "attitude": faction.attitude,
                "allied": True,
            }
        active_war = any(
            war.defender_id == faction_id and war.status == "active"
            for war in self.wars.values()
        )
        accepted = faction.attitude >= 50 and not active_war
        if accepted:
            faction.allied = True
            self.record_history(
                "alliance_formed",
                self.sect.master_id,
                f"Alliance formed with {faction.name}",
            )
        else:
            self.record_history(
                "alliance_rejected",
                self.sect.master_id,
                f"Alliance rejected by {faction.name}",
            )
        return {
            "accepted": accepted,
            "faction_id": faction_id,
            "attitude": faction.attitude,
            "allied": faction.allied,
        }

    def declare_war(
        self, faction_id: str, objective: str = "territory"
    ) -> dict[str, Any]:
        faction = self.factions.get(faction_id)
        if faction is None:
            raise KeyError(faction_id)
        if objective not in WAR_OBJECTIVES:
            raise ValueError(f"Unknown war objective: {objective}")
        if faction.allied:
            raise ValueError("Cannot declare war on an ally")
        if any(
            war.defender_id == faction_id and war.status == "active"
            for war in self.wars.values()
        ):
            raise ValueError("War is already active")
        war = War(
            id=f"war_{faction_id}_{len(self.wars)}",
            attacker_id=self.sect.id,
            defender_id=faction_id,
            objective=objective,
        )
        self.wars[war.id] = war
        self.record_history(
            "war_declared",
            self.sect.master_id,
            f"{self.sect.name} declared war on {faction.name}",
        )
        return {
            "war_id": war.id,
            "status": war.status,
            "objective": war.objective,
        }

    def _war_supplier_inventory(self, supplier: Character) -> dict[str, int]:
        if supplier.branch_id:
            branch = self.branches.get(supplier.branch_id)
            if branch is not None and branch.leader_id == supplier.id:
                return branch.inventory
        return supplier.inventory

    def send_war_supplies(
        self, war_id: str, supplier_id: str, items: dict[str, int]
    ) -> dict[str, Any]:
        war = self.wars.get(war_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        supplier = self._get_active_character(supplier_id)
        if not isinstance(items, dict) or not items:
            raise ValueError("War supplies cannot be empty")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
            ):
                raise ValueError("Invalid war supply item")
        inventory = self._war_supplier_inventory(supplier)
        for item, count in items.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            inventory[item] -= count
            war.supplies[item] = war.supplies.get(item, 0) + count
        self.record_history(
            "war_supplies_sent",
            supplier_id,
            f"{supplier.name} sent supplies to {war.id}",
        )
        return {"war_id": war_id, "supplies": deepcopy(war.supplies)}

    def update_war_logistics(self) -> None:
        for war in self.wars.values():
            if war.status != "active":
                continue
            consumed = False
            for item in ("pill", "herb", "food"):
                if war.supplies.get(item, 0) > 0:
                    war.supplies[item] -= 1
                    if war.supplies[item] == 0:
                        del war.supplies[item]
                    consumed = True
                    break
            if consumed:
                war.supply_shortage = max(0, war.supply_shortage - 1)
            else:
                war.supply_shortage += 1
            if war.supply_shortage == 3:
                self.record_history(
                    "war_supply_crisis",
                    self.sect.master_id,
                    f"War {war.id} has a supply crisis",
                )
                self.record_world_event(
                    "war_supply_crisis",
                    f"War {war.id} has a supply crisis",
                    actor_ids=[war.attacker_id, war.defender_id],
                    public=True,
                )

    def hire_mercenary(
        self, war_id: str, mercenary_id: str, fee: int
    ) -> MercenaryContract:
        war = self.wars.get(war_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        mercenary = self._get_active_character(mercenary_id)
        if mercenary.affiliation != "tan_tu":
            raise ValueError("Only tan tu can sign a mercenary contract")
        if mercenary_id in war.mercenary_ids:
            raise ValueError("Mercenary is already hired")
        if not isinstance(fee, int) or isinstance(fee, bool) or fee <= 0:
            raise ValueError("Mercenary fee must be a positive integer")
        if any(
            contract.war_id == war_id
            and contract.mercenary_id == mercenary_id
            and contract.status == "offered"
            for contract in self.mercenary_contracts.values()
        ):
            raise ValueError("Mercenary contract is already pending")
        contract = MercenaryContract(
            id=f"mercenary_{len(self.mercenary_contracts)}",
            war_id=war_id,
            mercenary_id=mercenary_id,
            fee=fee,
        )
        self.mercenary_contracts[contract.id] = contract
        self.record_history(
            "mercenary_offered",
            self.sect.master_id,
            f"Offered {mercenary.name} a mercenary contract",
        )
        return contract

    def respond_mercenary_contract(
        self, contract_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        contract = self.mercenary_contracts.get(contract_id)
        if contract is None:
            raise KeyError(contract_id)
        if character_id != contract.mercenary_id:
            raise ValueError("Only the mercenary can respond")
        if contract.status != "offered":
            raise ValueError("Mercenary contract is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        mercenary = self._get_active_character(character_id)
        war = self.wars.get(contract.war_id)
        if war is None:
            raise KeyError(contract.war_id)
        if war.status != "active":
            raise ValueError("War is not active")
        fee_paid = 0
        if decision == "accept":
            if mercenary.id in war.mercenary_ids:
                raise ValueError("Mercenary is already hired")
            if self.sect.treasury < contract.fee:
                raise ValueError("Insufficient sect treasury")
            self.transact(
                -contract.fee, f"Mercenary {mercenary.name}", mercenary.id
            )
            war.mercenary_ids.append(mercenary.id)
            contract.status = "active"
            fee_paid = contract.fee
        else:
            contract.status = "declined"
        self.record_history(
            f"mercenary_{contract.status}",
            mercenary.id,
            f"{mercenary.name} {decision} mercenary contract",
        )
        return {
            "status": contract.status,
            "war_id": war.id,
            "fee_paid": fee_paid,
        }

    def _army_owner(self, owner_type: str, owner_id: str) -> Any:
        if owner_type == "sect":
            if owner_id != self.sect.id:
                raise KeyError(owner_id)
            return self.sect
        if owner_type == "branch":
            owner = self.branches.get(owner_id)
        elif owner_type == "clan":
            owner = self.clans.get(owner_id)
        elif owner_type == "character":
            owner = self.characters.get(owner_id)
        else:
            raise ValueError(f"Unknown army owner type: {owner_type}")
        if owner is None:
            raise KeyError(owner_id)
        return owner

    def _owner_leader_id(self, owner_type: str, owner_id: str) -> str:
        owner = self._army_owner(owner_type, owner_id)
        if owner_type == "sect":
            return owner.master_id
        if owner_type == "character":
            return owner.id
        return owner.leader_id

    def _change_owner_treasury(
        self,
        owner_type: str,
        owner_id: str,
        amount: int,
        description: str,
        actor_id: str,
    ) -> int:
        owner = self._army_owner(owner_type, owner_id)
        if owner_type == "character":
            balance = owner.inventory.get("linh_thach", 0) + amount
            if balance < 0:
                raise ValueError("Insufficient character treasury")
            owner.inventory["linh_thach"] = balance
            return balance
        balance = owner.treasury + amount
        if balance < 0:
            raise ValueError("Insufficient owner treasury")
        owner.treasury = balance
        owner.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": amount,
                "balance": balance,
                "description": description,
            }
        )
        return balance

    def _validate_army_items(
        self, items: dict[str, int], allow_zero: bool = False
    ) -> None:
        if not isinstance(items, dict):
            raise ValueError("Army items must be a dictionary")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count < 0
                or (count == 0 and not allow_zero)
            ):
                raise ValueError(f"Invalid army item: {item}")

    def create_army(
        self,
        owner_type: str,
        owner_id: str,
        name: str,
        commander_id: str,
        troops: int = 0,
        equipment: dict[str, int] | None = None,
        supplies: dict[str, int] | None = None,
    ) -> Army:
        if owner_type not in ARMY_OWNER_TYPES:
            raise ValueError(f"Unknown army owner type: {owner_type}")
        self._army_owner(owner_type, owner_id)
        if not isinstance(name, str) or not name:
            raise ValueError("Army name cannot be empty")
        commander = self.characters.get(commander_id)
        if commander is None or not commander.is_active(self.year):
            raise ValueError("Army commander must be active")
        leader_id = self._owner_leader_id(owner_type, owner_id)
        if owner_type in {"branch", "clan", "character"} and commander_id != leader_id:
            raise ValueError("Commander must lead the army owner")
        if owner_type == "sect" and commander.affiliation == "tan_tu":
            raise ValueError("Tan tu cannot command a sect army")
        if not isinstance(troops, int) or isinstance(troops, bool) or troops < 0:
            raise ValueError("Army troops must be a non-negative integer")
        equipment = deepcopy(equipment or {})
        supplies = deepcopy(supplies or {})
        self._validate_army_items(equipment, allow_zero=True)
        self._validate_army_items(supplies, allow_zero=True)
        if "troops" in equipment or "troops" in supplies:
            raise ValueError("Troops must use the dedicated troops argument")
        inventory = self._owner_inventory(owner_type, owner_id)
        required = {"troops": troops}
        for item, count in [*equipment.items(), *supplies.items()]:
            required[item] = required.get(item, 0) + count
        for item, count in required.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item} in owner inventory")
        for item, count in required.items():
            if count == 0:
                continue
            inventory[item] -= count
            if inventory[item] == 0:
                del inventory[item]
        army = Army(
            id=f"army_{len(self.armies)}",
            name=name,
            owner_type=owner_type,
            owner_id=owner_id,
            commander_id=commander_id,
            troop_count=troops,
            equipment=equipment,
            supplies=supplies,
            created_year=self.year,
        )
        self.armies[army.id] = army
        self.record_history(
            "army_created", commander_id, f"{commander.name} created {name}"
        )
        return army

    def recruit_troops(self, army_id: str, count: int, cost: int) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
            raise ValueError("Recruit count must be a positive integer")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost <= 0:
            raise ValueError("Recruitment cost must be a positive integer")
        actor_id = self._owner_leader_id(army.owner_type, army.owner_id)
        actor = self.characters.get(actor_id)
        if actor is None or not actor.is_active(self.year):
            raise ValueError("Army owner leader must be active")
        self._change_owner_treasury(
            army.owner_type,
            army.owner_id,
            -cost,
            f"Recruit troops for {army.name}",
            actor_id,
        )
        army.troop_count += count
        self.record_history(
            "troops_recruited", actor_id, f"{army.name} recruited {count} troops"
        )
        return {"army_id": army_id, "troop_count": army.troop_count, "cost": cost}

    def send_army_supplies(
        self, army_id: str, items: dict[str, int]
    ) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        self._validate_army_items(items)
        if not items:
            raise ValueError("Army supplies cannot be empty")
        inventory = self._owner_inventory(army.owner_type, army.owner_id)
        for item, count in items.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            inventory[item] -= count
            if inventory[item] == 0:
                del inventory[item]
            army.supplies[item] = army.supplies.get(item, 0) + count
        self.record_history(
            "army_supplies_sent",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} received supplies",
        )
        return {"army_id": army_id, "supplies": deepcopy(army.supplies)}

    def update_armies(self) -> dict[str, dict[str, Any]]:
        report: dict[str, dict[str, Any]] = {}
        for army_id in sorted(self.armies):
            army = self.armies[army_id]
            if army.status != "active":
                continue
            required_food = max(1, army.troop_count // 100) if army.troop_count else 0
            if required_food and army.supplies.get("food", 0) >= required_food:
                army.supplies["food"] -= required_food
                if army.supplies["food"] == 0:
                    del army.supplies["food"]
                army.supply_shortage = max(0, army.supply_shortage - 1)
                army.morale = _clamp(army.morale + 1)
            elif required_food:
                army.supply_shortage += 1
                army.morale = _clamp(army.morale - 5)
                if army.supply_shortage == 3:
                    self.record_history(
                        "army_supply_crisis",
                        army.commander_id,
                        f"{army.name} has a supply crisis",
                    )
            else:
                army.morale = _clamp(army.morale + 1)
            commander = self.characters.get(army.commander_id)
            if commander is None or not commander.is_active(self.year):
                army.morale = _clamp(army.morale - 3)
            report[army_id] = {
                "troop_count": army.troop_count,
                "morale": army.morale,
                "supply_shortage": army.supply_shortage,
                "supplies": deepcopy(army.supplies),
            }
        return report

    def disband_army(self, army_id: str) -> dict[str, Any]:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active":
            raise ValueError("Army is not active")
        inventory = self._owner_inventory(army.owner_type, army.owner_id)
        returned = {"troops": army.troop_count}
        for item, count in [*army.equipment.items(), *army.supplies.items()]:
            returned[item] = returned.get(item, 0) + count
        for item, count in returned.items():
            inventory[item] = inventory.get(item, 0) + count
        army.troop_count = 0
        army.equipment = {}
        army.supplies = {}
        army.status = "disbanded"
        self.record_history(
            "army_disbanded",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} disbanded and returned assets",
        )
        return {"army_id": army_id, "returned": returned}

    def assign_army_to_war(self, army_id: str, war_id: str) -> dict[str, Any]:
        army = self.armies.get(army_id)
        war = self.wars.get(war_id)
        if army is None:
            raise KeyError(army_id)
        if war is None:
            raise KeyError(war_id)
        if war.status != "active" or army.status != "active":
            raise ValueError("War and army must be active")
        if war.attacker_id != self.sect.id or army.owner_type != "sect":
            raise ValueError("Only sect armies can join this war")
        if army_id in war.army_ids:
            raise ValueError("Army is already assigned to war")
        war.army_ids.append(army_id)
        self.record_history(
            "army_assigned_to_war",
            self._owner_leader_id(army.owner_type, army.owner_id),
            f"{army.name} joined {war.id}",
        )
        return {"war_id": war_id, "army_id": army_id}

    def army_power(self, army_id: str) -> float:
        army = self.armies.get(army_id)
        if army is None:
            raise KeyError(army_id)
        if army.status != "active" or army.troop_count <= 0:
            return 0.0
        commander = self.characters.get(army.commander_id)
        command = (
            commander.combat // 10
            if commander is not None and commander.is_active(self.year)
            else 0
        )
        base = (
            army.troop_count
            + sum(army.equipment.values())
            + command
            + army.veterans * 2
        )
        supply_factor = max(0.25, 1.0 - army.supply_shortage * 0.2)
        return round(base * (army.morale / 100) * supply_factor, 1)

    def _apply_army_losses(self, army_ids: list[str], losses: int) -> None:
        for army_id in army_ids:
            army = self.armies.get(army_id)
            if army is None or army.status != "active" or army.troop_count <= 0:
                continue
            troop_loss = min(army.troop_count, max(1, losses // 10))
            army.troop_count -= troop_loss
            army.veterans = max(0, army.veterans - 1)
            army.morale = _clamp(army.morale - 5)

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

    def _vassal_power(self, contract: VassalContract) -> float:
        if contract.status != "active":
            return 0.0
        if contract.vassal_type == "faction":
            faction = self.factions.get(contract.vassal_id)
            if faction is None:
                return 0.0
            return float(faction.military + faction.territory_defense // 2)
        _, leader_id = self._vassal_entity(contract.vassal_type, contract.vassal_id)
        leader = self.characters.get(leader_id)
        if leader is None or not leader.is_active(self.year):
            return 0.0
        leader_power = max(0, leader.power.get("military", 0)) // 2
        army_power = sum(
            self.army_power(army.id)
            for army in self.armies.values()
            if army.status == "active"
            and army.owner_type == contract.vassal_type
            and army.owner_id == contract.vassal_id
        )
        return float(leader_power + army_power)

    def vassal_military(self, patron_id: str | None = None) -> float:
        patron_id = patron_id or self.sect.id
        return round(
            sum(
                self._vassal_power(contract)
                for contract in self.vassal_contracts.values()
                if contract.patron_id == patron_id and contract.status == "active"
            ),
            1,
        )

    def _vassal_balance(self, contract: VassalContract) -> int:
        if contract.vassal_type == "faction":
            faction = self.factions.get(contract.vassal_id)
            if faction is None:
                raise KeyError(contract.vassal_id)
            return faction.treasury
        if contract.vassal_type == "character":
            character = self.characters.get(contract.vassal_id)
            if character is None:
                raise KeyError(contract.vassal_id)
            return character.inventory.get("linh_thach", 0)
        owner = self._army_owner(contract.vassal_type, contract.vassal_id)
        return owner.treasury

    def _spend_vassal(
        self, contract: VassalContract, amount: int, description: str
    ) -> None:
        if amount <= 0:
            return
        if self._vassal_balance(contract) < amount:
            raise ValueError("Insufficient vassal treasury")
        if contract.vassal_type in {"branch", "clan"}:
            self._change_owner_treasury(
                contract.vassal_type,
                contract.vassal_id,
                -amount,
                description,
                self.sect.master_id,
            )
        elif contract.vassal_type == "character":
            character = self.characters[contract.vassal_id]
            character.inventory["linh_thach"] -= amount
        else:
            self.factions[contract.vassal_id].treasury -= amount

    def update_vassals(self) -> dict[str, dict[str, Any]]:
        report: dict[str, dict[str, Any]] = {}
        for contract_id in sorted(self.vassal_contracts):
            contract = self.vassal_contracts[contract_id]
            if contract.status == "suspended":
                _, suspended_leader_id = self._vassal_entity(
                    contract.vassal_type, contract.vassal_id
                )
                suspended_leader = self.characters.get(suspended_leader_id)
                if suspended_leader is None or not suspended_leader.is_active(self.year):
                    report[contract_id] = {"status": contract.status}
                    continue
                contract.status = "active"
                self.record_history(
                    "vassal_resumed", self.sect.master_id, f"{contract_id} resumed"
                )
            if contract.status != "active":
                continue
            if (
                contract.duration_years is not None
                and self.year - contract.start_year >= contract.duration_years
            ):
                contract.status = "expired"
                self.record_history(
                    "vassal_expired", self.sect.master_id, f"{contract_id} expired"
                )
                report[contract_id] = {"status": contract.status}
                continue
            _, leader_id = self._vassal_entity(
                contract.vassal_type, contract.vassal_id
            )
            leader = self.characters.get(leader_id)
            if leader is None or not leader.is_active(self.year):
                contract.status = "suspended"
                self.record_history(
                    "vassal_suspended", self.sect.master_id, f"{contract_id} suspended"
                )
                report[contract_id] = {"status": contract.status}
                continue
            tribute = int(
                self._vassal_balance(contract)
                * float(contract.terms["tribute_rate"])
            )
            if tribute:
                self._spend_vassal(contract, tribute, f"Tribute from {contract_id}")
                self.transact(tribute, f"Vassal tribute {contract_id}", leader_id)
            required = contract.terms["military_obligation"]
            actual = self._vassal_power(contract)
            obligation_met = actual >= required
            if not obligation_met:
                leader.grievance = _clamp(leader.grievance + 5)
                self.sect.stability = _clamp(self.sect.stability - 1)
            if tribute or not obligation_met:
                self.record_history(
                    "vassal_updated",
                    leader_id,
                    f"{contract_id} tribute={tribute} obligation_met={obligation_met}",
                )
            report[contract_id] = {
                "status": contract.status,
                "tribute": tribute,
                "military": round(actual, 1),
                "obligation_met": obligation_met,
            }
        return report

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

    def deterrence_score(
        self, owner_type: str = "sect", owner_id: str | None = None
    ) -> float:
        owner_id = owner_id or self.sect.id
        self._army_owner(owner_type, owner_id)
        army_power = sum(
            self.army_power(army.id)
            for army in self.armies.values()
            if army.status == "active"
            and army.owner_type == owner_type
            and army.owner_id == owner_id
        )
        if owner_type == "sect":
            character_power = sum(
                max(0, character.power.get("military", 0))
                for character in self.characters.values()
                if character.is_active(self.year)
                and character.affiliation == "sect"
                and not self._is_vassal_character(character)
            )
            return round(army_power + character_power + self.vassal_military(owner_id), 1)
        leader_id = self._owner_leader_id(owner_type, owner_id)
        leader = self.characters.get(leader_id)
        leader_power = (
            max(0, leader.power.get("military", 0))
            if leader is not None and leader.is_active(self.year)
            else 0
        )
        return round(army_power + leader_power, 1)

    def deterrence_report(self) -> dict[str, Any]:
        return {
            "score": self.deterrence_score(),
            "armies": {
                army_id: self.army_power(army_id)
                for army_id, army in self.armies.items()
                if army.owner_type == "sect" and army.status == "active"
            },
            "vassal_military": self.vassal_military(),
            "active_wars": sum(
                1 for war in self.wars.values() if war.status == "active"
            ),
        }

    def _is_vassal_character(self, character: Character) -> bool:
        for contract in self.vassal_contracts.values():
            if contract.status not in {"active", "suspended"}:
                continue
            if contract.vassal_type == "character":
                if contract.vassal_id == character.id:
                    return True
            elif contract.vassal_type == "branch":
                if character.branch_id == contract.vassal_id:
                    return True
            elif contract.vassal_type == "clan":
                if character.clan_id == contract.vassal_id:
                    return True
            elif (
                contract.vassal_type == "faction"
                and character.faction_id == contract.vassal_id
            ):
                return True
        return False

    def _sect_war_characters(self) -> list[Character]:
        return [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.affiliation == "sect"
            and not self._is_vassal_character(character)
        ]

    def _war_participant_ids(self, war: War) -> set[str]:
        participant_ids = {
            character.id for character in self._sect_war_characters()
        }
        for mercenary_id in war.mercenary_ids:
            mercenary = self.characters.get(mercenary_id)
            if mercenary is not None and mercenary.is_active(self.year):
                participant_ids.add(mercenary.id)
        for contract_id in war.vassal_contract_ids:
            contract = self.vassal_contracts.get(contract_id)
            if contract is None or contract.status != "active":
                continue
            try:
                if contract.vassal_type == "character":
                    leader_id = contract.vassal_id
                else:
                    _, leader_id = self._vassal_entity(
                        contract.vassal_type, contract.vassal_id
                    )
            except (KeyError, ValueError):
                continue
            leader = self.characters.get(leader_id)
            if leader is not None and leader.is_active(self.year):
                participant_ids.add(leader.id)
        return participant_ids

    def _apply_attacker_losses(
        self, losses: int, character_ids: set[str] | None = None
    ) -> None:
        military_characters = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.power.get("military", 0) > 0
            and (character_ids is None or character.id in character_ids)
        ]
        if not military_characters:
            return
        per_character = max(1, losses // len(military_characters))
        for character in military_characters:
            character.power["military"] = max(
                0, character.power["military"] - per_character
            )

    def fight_war(
        self,
        war_id: str,
        support_branch_id: str | None = None,
        pill_support: int = 0,
    ) -> dict[str, Any]:
        if war_id not in self.wars:
            raise KeyError(war_id)
        war = self.wars[war_id]
        if war.status != "active":
            raise ValueError("War is not active")
        faction = self.factions.get(war.defender_id)
        if faction is None:
            raise KeyError(war.defender_id)
        if (
            not isinstance(pill_support, int)
            or isinstance(pill_support, bool)
            or pill_support < 0
        ):
            raise ValueError("Pill support must be a non-negative integer")
        participant_ids = self._war_participant_ids(war)
        attacker_power = sum(
            max(0, character.power.get("military", 0))
            for character in self._sect_war_characters()
        )
        attacker_power += sum(
            max(1, self.characters[mercenary_id].power.get("military", 0) // 2)
            for mercenary_id in war.mercenary_ids
            if mercenary_id in self.characters
            and self.characters[mercenary_id].is_active(self.year)
        )
        attacker_power += sum(
            self.army_power(army_id)
            for army_id in war.army_ids
            if army_id in self.armies
        )
        attacker_power += sum(
            self._vassal_power(self.vassal_contracts[contract_id])
            for contract_id in war.vassal_contract_ids
            if contract_id in self.vassal_contracts
        )
        attacker_power = max(0, attacker_power - war.supply_shortage * 5)
        if pill_support:
            if support_branch_id is None:
                raise ValueError("Support branch is required for pill support")
            branch = self.branches.get(support_branch_id)
            if branch is None:
                raise KeyError(support_branch_id)
            if branch.inventory.get("pill", 0) < pill_support:
                raise ValueError("Insufficient pills for war support")
            branch.inventory["pill"] -= pill_support
            attacker_power += pill_support * 2
        defender_power = faction.military + faction.territory_defense
        attacker_power += self.random.randint(0, 20)
        defender_power += self.random.randint(0, 20)
        war.rounds += 1
        if attacker_power > defender_power:
            war.status = "attacker_won"
            war.defender_losses = max(1, defender_power // 10)
            faction.military = max(0, faction.military - war.defender_losses)
            war.loot = min(max(1, defender_power // 20), faction.treasury)
            self._apply_army_losses(war.army_ids, war.defender_losses)
            if war.loot:
                faction.treasury -= war.loot
                faction.ledger.append(
                    {
                        "year": self.year,
                        "actor_id": self.sect.master_id,
                        "amount": -war.loot,
                        "balance": faction.treasury,
                        "description": f"Loot paid to {self.sect.name}",
                    }
                )
                self.transact(
                    war.loot, f"Loot from {faction.name}", self.sect.master_id
                )
            self.record_history(
                "war_won",
                self.sect.master_id,
                f"{self.sect.name} defeated {faction.name}",
            )
        elif defender_power > attacker_power:
            war.status = "defender_won"
            war.attacker_losses = max(1, attacker_power // 10)
            self._apply_attacker_losses(war.attacker_losses, participant_ids)
            self._apply_army_losses(war.army_ids, war.attacker_losses)
            war.defender_losses = max(1, attacker_power // 20)
            faction.military = max(0, faction.military - war.defender_losses)
            self.record_history(
                "war_defended",
                self.sect.master_id,
                f"{faction.name} repelled {self.sect.name}",
            )
        else:
            war.status = "stalemate"
            war.attacker_losses = max(1, attacker_power // 20)
            war.defender_losses = max(1, defender_power // 20)
            self._apply_attacker_losses(war.attacker_losses, participant_ids)
            self._apply_army_losses(war.army_ids, war.attacker_losses)
            faction.military = max(0, faction.military - war.defender_losses)
            self.record_history(
                "war_stalemate",
                self.sect.master_id,
                f"War with {faction.name} ended in stalemate",
            )
        return {
            "war_id": war.id,
            "status": war.status,
            "attacker_power": round(attacker_power, 1),
            "defender_power": round(defender_power, 1),
            "attacker_losses": war.attacker_losses,
            "defender_losses": war.defender_losses,
            "loot": war.loot,
        }

    def _owner_inventory(self, owner_type: str, owner_id: str) -> dict[str, int]:
        if owner_type == "sect":
            if owner_id != self.sect.id:
                raise KeyError(owner_id)
            return self.sect.inventory
        if owner_type == "branch":
            branch = self.branches.get(owner_id)
            if branch is None:
                raise KeyError(owner_id)
            return branch.inventory
        if owner_type == "clan":
            clan = self.clans.get(owner_id)
            if clan is None:
                raise KeyError(owner_id)
            return clan.inventory
        if owner_type == "character":
            character = self.characters.get(owner_id)
            if character is None:
                raise KeyError(owner_id)
            return character.inventory
        raise ValueError(f"Unknown owner type: {owner_type}")

    def create_trade_route(
        self,
        name: str,
        source_type: str,
        source_id: str,
        target_type: str,
        target_id: str,
        transport_years: int = 1,
    ) -> TradeRoute:
        if not isinstance(name, str) or not name:
            raise ValueError("Trade route name cannot be empty")
        if (source_type, source_id) == (target_type, target_id):
            raise ValueError("Trade route endpoints must differ")
        if (
            not isinstance(transport_years, int)
            or isinstance(transport_years, bool)
            or transport_years <= 0
        ):
            raise ValueError("Transport time must be a positive integer")
        self._owner_inventory(source_type, source_id)
        self._owner_inventory(target_type, target_id)
        route = TradeRoute(
            id=f"trade_route_{len(self.trade_routes)}",
            name=name,
            source_type=source_type,
            source_id=source_id,
            target_type=target_type,
            target_id=target_id,
            transport_years=transport_years,
        )
        self.trade_routes[route.id] = route
        self.record_history(
            "trade_route_created", self.sect.master_id, f"Created {name}"
        )
        return route

    def _shipment_source_inventory(self, shipment: Shipment) -> dict[str, int]:
        if shipment.source_type and shipment.source_id:
            return self._owner_inventory(shipment.source_type, shipment.source_id)
        route = self.trade_routes.get(shipment.route_id)
        if route is None:
            raise KeyError(shipment.route_id)
        return self._owner_inventory(route.source_type, route.source_id)

    def _refund_shipment(self, shipment: Shipment) -> None:
        if shipment.refunded:
            return
        inventory = self._shipment_source_inventory(shipment)
        for item, count in shipment.items.items():
            inventory[item] = inventory.get(item, 0) + count
        shipment.refunded = True

    def dispatch_shipment(
        self, route_id: str, operator_id: str, items: dict[str, int]
    ) -> Shipment:
        route = self.trade_routes.get(route_id)
        if route is None:
            raise KeyError(route_id)
        operator = self._get_active_character(operator_id)
        if not isinstance(items, dict) or not items:
            raise ValueError("Shipment items cannot be empty")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
            ):
                raise ValueError("Invalid shipment item")
        if route.source_type == "branch":
            source = self.branches.get(route.source_id)
            if source is None:
                raise KeyError(route.source_id)
            if operator_id != source.leader_id:
                raise ValueError("Only the source branch leader can dispatch")
        elif route.source_type == "clan":
            source = self.clans.get(route.source_id)
            if source is None:
                raise KeyError(route.source_id)
            if operator_id != source.leader_id:
                raise ValueError("Only the source clan leader can dispatch")
        elif route.source_type == "sect":
            if route.source_id != self.sect.id or operator_id != self.sect.master_id:
                raise ValueError("Only the sect master can dispatch sect goods")
        elif route.source_type == "character":
            if operator_id != route.source_id:
                raise ValueError("Personal shipment requires the owner as operator")
        else:
            raise ValueError(f"Unknown shipment source type: {route.source_type}")
        source_inventory = self._owner_inventory(route.source_type, route.source_id)
        for item, count in items.items():
            if source_inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in items.items():
            source_inventory[item] -= count
        shipment = Shipment(
            id=f"shipment_{len(self.shipments)}",
            route_id=route_id,
            operator_id=operator_id,
            items=deepcopy(items),
            dispatched_year=self.year,
            source_type=route.source_type,
            source_id=route.source_id,
        )
        self.shipments[shipment.id] = shipment
        self.record_history(
            "shipment_dispatched",
            operator_id,
            f"{operator.name} dispatched goods on {route.name}",
        )
        return shipment

    def update_shipments(self) -> None:
        for shipment in list(self.shipments.values()):
            if shipment.status != "in_transit":
                continue
            route = self.trade_routes.get(shipment.route_id)
            if route is None:
                try:
                    self._refund_shipment(shipment)
                except (KeyError, ValueError):
                    continue
                shipment.status = "failed"
                continue
            shipment.progress += 1
            if shipment.progress < route.transport_years:
                continue
            try:
                target_inventory = self._owner_inventory(
                    route.target_type, route.target_id
                )
            except (KeyError, ValueError):
                try:
                    self._refund_shipment(shipment)
                except (KeyError, ValueError):
                    continue
                shipment.status = "failed"
                continue
            for item, count in shipment.items.items():
                target_inventory[item] = target_inventory.get(item, 0) + count
            shipment.status = "delivered"
            shipment.delivered_year = self.year
            self.record_history(
                "shipment_delivered",
                shipment.operator_id,
                f"{shipment.operator_id} delivered goods on {route.name}",
            )
            self.record_world_event(
                "shipment_delivered",
                f"Goods delivered on {route.name}",
                actor_ids=[shipment.operator_id],
                public=False,
            )

    def cancel_shipment(self, shipment_id: str) -> dict[str, Any]:
        shipment = self.shipments.get(shipment_id)
        if shipment is None:
            raise KeyError(shipment_id)
        if shipment.status != "in_transit":
            raise ValueError("Shipment is not in transit")
        route = self.trade_routes.get(shipment.route_id)
        try:
            self._refund_shipment(shipment)
        except (KeyError, ValueError) as error:
            raise ValueError(
                "Shipment source is unavailable; shipment remains in transit"
            ) from error
        shipment.status = "cancelled"
        shipment.delivered_year = self.year
        route_name = route.name if route is not None else shipment.route_id
        self.record_history(
            "shipment_cancelled",
            shipment.operator_id,
            f"{shipment.operator_id} cancelled shipment on {route_name}",
        )
        return {"status": shipment.status, "refunded": deepcopy(shipment.items)}

    def _production_inventory(
        self, branch_id: str | None, character_id: str | None
    ) -> dict[str, int]:
        if (branch_id is None) == (character_id is None):
            raise ValueError("Choose exactly one production owner")
        if branch_id is not None:
            branch = self.branches.get(branch_id)
            if branch is None:
                raise KeyError(branch_id)
            return branch.inventory
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        return character.inventory

    def register_recipe(
        self,
        recipe_id: str,
        name: str,
        inputs: dict[str, int],
        outputs: dict[str, int],
        skill: str = "crafting",
        required_skill: int = 0,
        duration_years: int = 1,
    ) -> CraftRecipe:
        if not recipe_id or recipe_id in self.craft_recipes:
            raise ValueError("Recipe id must be unique and non-empty")
        if not isinstance(name, str) or not name:
            raise ValueError("Recipe name cannot be empty")
        if not isinstance(skill, str) or not skill:
            raise ValueError("Recipe skill cannot be empty")
        if (
            not isinstance(required_skill, int)
            or isinstance(required_skill, bool)
            or required_skill < 0
        ):
            raise ValueError("Required skill must be a non-negative integer")
        if (
            not isinstance(duration_years, int)
            or isinstance(duration_years, bool)
            or duration_years <= 0
        ):
            raise ValueError("Recipe duration must be a positive integer")
        for label, values in (("inputs", inputs), ("outputs", outputs)):
            if not isinstance(values, dict) or not values:
                raise ValueError(f"Recipe {label} cannot be empty")
            for item, count in values.items():
                if (
                    not isinstance(item, str)
                    or not item
                    or not isinstance(count, int)
                    or isinstance(count, bool)
                    or count <= 0
                ):
                    raise ValueError(f"Invalid recipe {label} item")
        recipe = CraftRecipe(
            id=recipe_id,
            name=name,
            inputs=deepcopy(inputs),
            outputs=deepcopy(outputs),
            skill=skill,
            required_skill=required_skill,
            duration_years=duration_years,
        )
        self.craft_recipes[recipe_id] = recipe
        self.record_history(
            "recipe_registered", self.sect.master_id, f"Registered {name}"
        )
        return recipe

    def start_production(
        self,
        recipe_id: str,
        quantity: int,
        operator_id: str,
        branch_id: str | None = None,
        character_id: str | None = None,
    ) -> ProductionBatch:
        recipe = self.craft_recipes.get(recipe_id)
        if recipe is None:
            raise KeyError(recipe_id)
        operator = self._get_active_character(operator_id)
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError("Production quantity must be a positive integer")
        if (branch_id is None) == (character_id is None):
            raise ValueError("Choose exactly one production owner")
        if branch_id is not None:
            branch = self.branches.get(branch_id)
            if branch is None:
                raise KeyError(branch_id)
            if operator_id != branch.leader_id:
                raise ValueError("Only the branch leader can use branch inventory")
        else:
            owner = self.characters.get(character_id)
            if owner is None:
                raise KeyError(character_id)
            if operator_id != character_id:
                raise ValueError("Personal production requires the owner as operator")
        if getattr(operator, recipe.skill, 0) < recipe.required_skill:
            raise ValueError("Operator skill is too low")
        inventory = self._production_inventory(branch_id, character_id)
        consumed = {
            item: count * quantity for item, count in recipe.inputs.items()
        }
        for item, count in consumed.items():
            if inventory.get(item, 0) < count:
                raise ValueError(f"Insufficient {item}")
        for item, count in consumed.items():
            inventory[item] -= count
        batch = ProductionBatch(
            id=f"production_{len(self.production_batches)}",
            recipe_id=recipe_id,
            operator_id=operator_id,
            quantity=quantity,
            branch_id=branch_id,
            character_id=character_id,
            started_year=self.year,
            consumed=consumed,
        )
        self.production_batches[batch.id] = batch
        self.record_history(
            "production_started",
            operator_id,
            f"{operator.name} started {recipe.name} x{quantity}",
        )
        return batch

    def _refund_production(self, batch: ProductionBatch) -> None:
        if batch.refunded:
            return
        inventory = self._production_inventory(
            batch.branch_id, batch.character_id
        )
        for item, count in batch.consumed.items():
            inventory[item] = inventory.get(item, 0) + count
        batch.refunded = True

    def update_production(self) -> None:
        for batch in list(self.production_batches.values()):
            if batch.status != "active":
                continue
            recipe = self.craft_recipes.get(batch.recipe_id)
            if recipe is None:
                try:
                    self._refund_production(batch)
                except (KeyError, ValueError):
                    continue
                batch.status = "failed"
                continue
            operator = self.characters.get(batch.operator_id)
            if operator is None or not operator.is_active(self.year):
                continue
            try:
                inventory = self._production_inventory(
                    batch.branch_id, batch.character_id
                )
            except (KeyError, ValueError):
                continue
            batch.progress += 1
            required_years = recipe.duration_years * batch.quantity
            if batch.progress < required_years:
                continue
            skill_value = getattr(operator, recipe.skill, 0)
            bonus = min(
                0.5, max(0.0, (skill_value - recipe.required_skill) / 200)
            )
            for item, count in recipe.outputs.items():
                produced = max(
                    1, int(count * batch.quantity * (1 + bonus) + 0.5)
                )
                inventory[item] = inventory.get(item, 0) + produced
                batch.produced[item] = batch.produced.get(item, 0) + produced
            batch.status = "completed"
            batch.completed_year = self.year
            self.record_history(
                "production_completed",
                batch.operator_id,
                f"{operator.name} completed {recipe.name}",
            )
            self.record_world_event(
                "production_completed",
                f"{operator.name} completed {recipe.name}",
                actor_ids=[batch.operator_id],
                public=False,
            )

    def cancel_production(self, batch_id: str) -> dict[str, Any]:
        batch = self.production_batches.get(batch_id)
        if batch is None:
            raise KeyError(batch_id)
        if batch.status != "active":
            raise ValueError("Production batch is not active")
        try:
            self._refund_production(batch)
        except (KeyError, ValueError) as error:
            raise ValueError(
                "Production owner is unavailable; batch remains active"
            ) from error
        batch.status = "cancelled"
        batch.completed_year = self.year
        self.record_history(
            "production_cancelled",
            batch.operator_id,
            f"{batch.operator_id} cancelled {batch.recipe_id}",
        )
        return {"status": batch.status, "refunded": deepcopy(batch.consumed)}

    def _sell_branch_goods(
        self,
        branch: Branch,
        items: dict[str, int],
        price: int,
        actor_id: str,
    ) -> None:
        if not items or not isinstance(price, int) or isinstance(price, bool) or price <= 0:
            raise ValueError("Branch sale requires items and a positive price")
        for item, count in items.items():
            if (
                not isinstance(item, str)
                or not item
                or not isinstance(count, int)
                or isinstance(count, bool)
                or count <= 0
                or branch.inventory.get(item, 0) < count
            ):
                raise ValueError(f"Insufficient {item} for branch sale")
        if self.sect.treasury < price:
            raise ValueError("Insufficient sect treasury for branch sale")
        for item, count in items.items():
            branch.inventory[item] -= count
            if branch.inventory[item] == 0:
                del branch.inventory[item]
            self.sect.inventory[item] = self.sect.inventory.get(item, 0) + count
        self.transact(-price, f"{branch.name} sold goods", actor_id)
        branch.treasury += price
        branch.ledger.append(
            {
                "year": self.year,
                "actor_id": actor_id,
                "amount": price,
                "balance": branch.treasury,
                "description": f"Sale to {self.sect.name}",
            }
        )

    def produce(self) -> None:
        for branch in self.branches.values():
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year) or leader.crafting <= 0:
                continue
            herb_count = branch.inventory.get("herb", 0)
            batches = min(herb_count // 2, max(1, leader.crafting // 20))
            if batches <= 0:
                continue
            branch.inventory["herb"] = herb_count - batches * 2
            branch.inventory["pill"] = branch.inventory.get("pill", 0) + batches
            contract = self.contracts.get(branch.id)
            if contract is None:
                continue
            reserve = int(self.sect.policies.get("production_reserve", 0))
            available = max(0, branch.inventory["pill"] - reserve)
            delivered = min(
                contract.production_obligation,
                available,
                self.sect.treasury // 2,
            )
            if delivered <= 0:
                continue
            self._sell_branch_goods(
                branch, {"pill": delivered}, delivered * 2, leader.id
            )

    def collect_tribute(self) -> None:
        for branch in self.branches.values():
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year):
                continue
            contract = self.contracts.get(branch.id)
            if contract is None:
                continue
            cap = float(self.sect.policies.get("tribute_rate_cap", 1.0))
            rate = max(0.0, min(1.0, contract.tribute_rate, cap))
            tribute = int(branch.treasury * rate)
            if tribute <= 0:
                continue
            branch.treasury -= tribute
            branch.ledger.append(
                {
                    "year": self.year,
                    "actor_id": leader.id,
                    "amount": -tribute,
                    "balance": branch.treasury,
                    "description": f"Tribute to {self.sect.name}",
                }
            )
            self.transact(tribute, f"{branch.name} paid tribute", leader.id)

    def update_politics(self) -> None:
        for character in list(self.characters.values()):
            if not character.is_active(self.year):
                continue
            if character.affiliation == "tan_tu":
                continue
            contract = (
                self.contracts.get(character.branch_id)
                if character.branch_id
                else None
            )
            pressure = 0
            if contract is not None:
                cap = float(self.sect.policies.get("tribute_rate_cap", 1.0))
                effective_rate = min(max(0.0, contract.tribute_rate), cap)
                pressure += int(effective_rate * 40)
                pressure += max(0, int((0.7 - contract.autonomy) * 20))
            memory_pressure = sum(
                memory.weight
                for memory in character.memories
                if memory.kind in {"punishment", "betrayal", "denied_successor"}
            )
            character.grievance = _clamp(
                character.grievance
                + character.ambition // 25
                + pressure
                + min(10, memory_pressure)
                - character.loyalty.get("sect", 50) // 20
            )
            character.satisfaction = _clamp(
                character.satisfaction
                - pressure // 10
                + (character.loyalty.get("sect", 50) - 50) // 10
            )
            if (
                character.lineage_id is not None
                and character.faction_id is None
                and character.grievance >= 50
                and sum(
                    1
                    for member in self.characters.values()
                    if member.lineage_id == character.lineage_id
                    and member.is_active(self.year)
                )
                >= 2
            ):
                character.faction_id = character.lineage_id
                self.record_history(
                    "lineage_activated",
                    character.id,
                    f"{character.name} activated lineage {character.lineage_id}",
                )
            if (
                character.grievance < 70
                or character.ambition < 60
                or character.role not in {"elder", "branch_leader"}
            ):
                continue
            character.faction_id = character.faction_id or f"faction_{character.id}"
            character.power["office"] = character.power.get("office", 0.0) + 5.0
            master = self.characters.get(self.sect.master_id)
            master_is_secluded = master is not None and not master.is_active(self.year)
            regent = (
                self.characters.get(self.sect.regent_id)
                if self.sect.regent_id
                else None
            )
            if master_is_secluded and (
                regent is None
                or self._score(character, "sect_leadership")
                > self._score(regent, "sect_leadership")
            ):
                self.sect.regent_id = character.id
                self.record_history(
                    "regent_changed",
                    character.id,
                    f"{character.name} replaced the regent",
                )
            else:
                self.record_history(
                    "political_challenge",
                    character.id,
                    f"{character.name} challenged the power structure",
                )
            if (
                character.branch_id
                and contract is not None
                and character.loyalty.get("clan", 0) >= 80
                and contract.autonomy < 0.4
            ):
                self.record_history(
                    "secession_risk",
                    character.id,
                    f"{character.name} has a secession risk",
                )
            character.grievance = 30

    def add_memory(
        self, character_id: str, kind: str, summary: str, weight: int = 1
    ) -> Memory:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive:
            raise ValueError("Dead characters cannot form memories")
        if not isinstance(weight, int) or isinstance(weight, bool) or weight <= 0:
            raise ValueError("Memory weight must be a positive integer")
        memory = Memory(year=self.year, kind=kind, summary=summary, weight=weight)
        character.memories.append(memory)
        self.record_history("memory_recorded", character_id, summary)
        return memory

    def add_goal(
        self, character_id: str, kind: str, target: str, required: int = 100
    ) -> Goal:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive:
            raise ValueError("Dead characters cannot form goals")
        if kind not in {"breakthrough", "found_faction", "avenge", "create_doctrine"}:
            raise ValueError(f"Unknown goal kind: {kind}")
        if not target:
            raise ValueError("Goal target cannot be empty")
        if not isinstance(required, int) or isinstance(required, bool) or required <= 0:
            raise ValueError("Goal required progress must be a positive integer")
        if kind == "avenge" and target == character_id:
            raise ValueError("A character cannot avenge themselves")
        goal = Goal(
            id=f"goal_{character_id}_{len(character.goals)}",
            kind=kind,
            target=target,
            required=required,
        )
        character.goals.append(goal)
        self.record_history(
            "goal_started", character_id, f"{character.name} started {kind}"
        )
        return goal

    def _goal_gain(self, character: Character, goal: Goal) -> int:
        if goal.kind == "breakthrough":
            gain = max(1, character.cultivation // 100)
        elif goal.kind == "found_faction":
            gain = max(1, character.administration // 20)
            if "tham_quyen" in character.traits:
                gain += 2
        elif goal.kind == "avenge":
            gain = max(1, character.combat // 20)
            if "hieu_chien" in character.traits:
                gain += 2
        else:
            gain = max(1, character.cultivation // 150)
        if "can_trong" in character.traits:
            gain = max(1, gain - 1)
        return gain

    def _complete_goal(self, character: Character, goal: Goal) -> None:
        if goal.kind == "breakthrough":
            character.cultivation += 10
            character.power["cultivation"] = character.power.get("cultivation", 0) + 10
        elif goal.kind == "found_faction":
            character.faction_id = goal.target
            character.power["office"] = character.power.get("office", 0) + 10
            character.power["relationships"] = (
                character.power.get("relationships", 0) + 5
            )
        elif goal.kind == "avenge":
            target = self.characters.get(goal.target)
            if target is not None:
                target.satisfaction = _clamp(target.satisfaction - 10)
            character.grievance = _clamp(character.grievance - 20)
            character.power["military"] = character.power.get("military", 0) + 5
        else:
            character.power["doctrine"] = character.power.get("doctrine", 0) + 10
        self.record_history(
            "goal_completed", character.id, f"{character.name} completed {goal.kind}"
        )

    def update_goals(self) -> None:
        for character in list(self.characters.values()):
            if not character.is_active(self.year):
                continue
            for goal in character.goals:
                if goal.completed:
                    continue
                goal.progress = min(
                    goal.required, goal.progress + self._goal_gain(character, goal)
                )
                if goal.progress >= goal.required:
                    goal.completed = True
                    self._complete_goal(character, goal)

    def resolve_conflict(
        self, character_id: str, sect_order: str, clan_order: str
    ) -> dict[str, Any]:
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if not character.alive or not character.is_active(self.year):
            raise ValueError("Character is not active")
        if not sect_order or not clan_order:
            raise ValueError("Conflict orders cannot be empty")
        if character.affiliation == "tan_tu":
            return {
                "decision": "independent",
                "character_id": character_id,
                "choice": "tan_tu",
            }
        if sect_order == clan_order:
            return {
                "decision": "aligned",
                "character_id": character_id,
                "choice": sect_order,
            }
        traits = set(character.traits)
        sect_score = float(character.loyalty.get("sect", 50))
        clan_score = float(character.loyalty.get("clan", 50))
        master_score = float(character.loyalty.get("master", 50))
        if "trung_nghia" in traits:
            sect_score += 15
            master_score += 10
        if "trong_tinh" in traits:
            clan_score += 15
        if "ho_doan" in traits:
            clan_score += 10
        if "tham_quyen" in traits:
            sect_score += 5
            master_score += 10
        memory_multiplier = 0.5 if "vong_ân" in traits else 1.0
        for memory in character.memories:
            if memory.kind in {"punishment", "betrayal", "denied_successor"}:
                sect_score -= memory.weight * 2 * memory_multiplier
                master_score -= memory.weight * 2 * memory_multiplier
            elif memory.kind in {"on_rescue", "on_teaching", "on_mentorship"}:
                sect_score += memory.weight * 2
                master_score += memory.weight * 2
        mediate_score = (
            40
            + character.administration // 2
            + (
                character.loyalty.get("sect", 50)
                + character.loyalty.get("clan", 50)
            )
            // 10
        )
        if "can_trong" in traits:
            mediate_score += 10
        if "hieu_chien" in traits:
            mediate_score -= 10
        defect_score = (
            max(0.0, clan_score - sect_score)
            + character.grievance // 2
            + character.ambition // 4
        )
        if "trung_nghia" in traits:
            defect_score -= 20
        if (
            clan_score >= sect_score + 20
            and character.grievance >= 50
            and master_score < 60
            and defect_score >= 40
        ):
            decision = "defect_clan"
        elif mediate_score >= max(sect_score, clan_score):
            decision = "mediate"
        elif clan_score > sect_score:
            decision = "follow_clan"
        else:
            decision = "follow_sect"
        scores = {
            "sect": round(sect_score, 1),
            "clan": round(clan_score, 1),
            "master": round(master_score, 1),
            "mediate": round(mediate_score, 1),
            "defect": round(defect_score, 1),
        }
        if decision == "follow_sect":
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) + 3
            )
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) - 2
            )
            character.grievance = _clamp(character.grievance + 5)
        elif decision == "follow_clan":
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 3
            )
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) - 2
            )
            character.satisfaction = _clamp(character.satisfaction + 5)
            character.grievance = _clamp(character.grievance + 5)
        elif decision == "mediate":
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) + 1
            )
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 1
            )
            character.grievance = _clamp(character.grievance - 5)
            character.satisfaction = _clamp(character.satisfaction + 3)
        else:
            character.loyalty["clan"] = _clamp(
                character.loyalty.get("clan", 50) + 5
            )
            character.loyalty["sect"] = _clamp(
                character.loyalty.get("sect", 50) - 10
            )
            character.loyalty["master"] = _clamp(
                character.loyalty.get("master", 50) - 10
            )
            character.faction_id = character.clan_id or f"faction_{character.id}"
            character.grievance = _clamp(character.grievance - 10)
        history_kind = (
            "defected_to_clan" if decision == "defect_clan" else "conflict_resolved"
        )
        self.record_history(
            history_kind,
            character_id,
            f"{decision}: {sect_order} versus {clan_order}",
        )
        return {
            "decision": decision,
            "character_id": character_id,
            "sect_order": sect_order,
            "clan_order": clan_order,
            "scores": scores,
        }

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

    def update_lifecycle(self) -> dict[str, Any]:
        active = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.affiliation != "tan_tu"
        ]
        average_grievance = (
            sum(character.grievance for character in active) / len(active)
            if active
            else 100
        )
        territories = list(self.territories.values())
        average_fertility = (
            sum(territory.fertility for territory in territories) / len(territories)
            if territories
            else 70
        )
        active_wars = sum(
            1 for war in self.wars.values() if war.status == "active"
        )
        if (
            self.sect.treasury >= 500
            and average_fertility >= 50
            and average_grievance < 50
        ):
            vitality_delta = 2
        elif (
            self.sect.treasury < 100
            or average_fertility < 30
            or average_grievance >= 70
        ):
            vitality_delta = -3
        else:
            vitality_delta = 1 if average_grievance < 60 else 0
        if average_grievance >= 70 or active_wars > 0:
            stability_delta = -5
        elif average_grievance < 40 and active_wars == 0:
            stability_delta = 2
        else:
            stability_delta = 0
        self.sect.vitality = _clamp(self.sect.vitality + vitality_delta)
        self.sect.stability = _clamp(self.sect.stability + stability_delta)
        previous_stage = self.sect.stage
        if self.sect.vitality <= 0 or self.sect.stability <= 0:
            new_stage = "collapsed"
        elif self.sect.vitality < 30 or self.sect.stability < 30:
            new_stage = "declining"
        elif self.sect.vitality >= 80 and self.sect.stability >= 80:
            new_stage = "prosperous"
        elif (
            previous_stage in {"collapsed", "declining", "revived"}
            and self.sect.vitality >= 50
            and self.sect.stability >= 50
        ):
            new_stage = "revived"
        elif self.sect.vitality >= 50 and self.sect.stability >= 50:
            new_stage = "rising"
        else:
            new_stage = previous_stage
        if new_stage != previous_stage:
            self.sect.stage = new_stage
            self.record_history(
                "lifecycle_changed",
                self.sect.master_id,
                f"{previous_stage} -> {new_stage}",
            )
            self.record_world_event(
                "lifecycle_changed",
                f"{self.sect.name}: {previous_stage} -> {new_stage}",
                actor_ids=[self.sect.master_id],
                public=True,
            )
        return {
            "stage": self.sect.stage,
            "vitality": self.sect.vitality,
            "stability": self.sect.stability,
            "average_grievance": round(average_grievance, 1),
            "average_fertility": round(average_fertility, 1),
            "active_wars": active_wars,
        }

    def advance_year(self) -> None:
        self.year += 1
        for character in list(self.characters.values()):
            if not character.alive:
                continue
            character.age += 1
            if (
                character.secluded_until is not None
                and self.year >= character.secluded_until
            ):
                self.exit_seclusion(character.id)
        self.update_social_roles()
        self.update_elder_seats()
        self.update_territories()
        self.produce()
        self.update_production()
        self.update_shipments()
        self.update_war_logistics()
        self.update_armies()
        self.update_vassals()
        self.collect_tribute()
        self.update_goals()
        self.update_orders()
        self.update_party_tasks()
        self.update_politics()
        self.update_lifecycle()
        self.update_clans()
        self.update_reputation()
        self.update_world_events()

    def _has_no_annual_activity(self) -> bool:
        collections = (
            self.characters,
            self.branches,
            self.clans,
            self.territories,
            self.wars,
            self.orders,
            self.production_batches,
            self.shipments,
            self.armies,
            self.vassal_contracts,
            self.party_tasks,
            self.elder_seats,
            self.personal_contracts,
        )
        return not any(collections) and not any(
            change.status == "pending"
            for change in self.reputation_changes.values()
        )

    def _quiet_stable(self) -> bool:
        return (
            self._has_no_annual_activity()
            and self.sect.vitality == 0
            and self.sect.stability == 0
            and self.sect.stage == "collapsed"
        )

    def _fast_forward_stable_years(self, years: int) -> None:
        start_year = self.year
        end_year = start_year + years
        first_pulse = start_year + (10 - start_year % 10) % 10
        if first_pulse <= start_year:
            first_pulse += 10
        if first_pulse > end_year:
            self.year = end_year
            return
        pulse_count = (end_year - first_pulse) // 10 + 1
        if pulse_count > WORLD_EVENT_LIMIT:
            skipped = pulse_count - WORLD_EVENT_LIMIT
            next_id = max(
                self.world_event_sequence, self._world_event_id_ceiling()
            )
            self.world_event_sequence = next_id + skipped
            first_pulse += skipped * 10
            pulse_count = WORLD_EVENT_LIMIT
        try:
            for index in range(pulse_count):
                self.year = first_pulse + index * 10
                self.update_world_events()
        finally:
            self.year = end_year

    def run_years(self, years: int) -> Simulation:
        if (
            not isinstance(years, int)
            or isinstance(years, bool)
            or years < 0
        ):
            raise ValueError("Years must be a non-negative integer")
        if years >= TIME_SKIP_THRESHOLD and self._has_no_annual_activity():
            remaining = years
            while remaining > 0 and not self._quiet_stable():
                self.advance_year()
                remaining -= 1
            if remaining > 0:
                self._fast_forward_stable_years(remaining)
            return self
        for _ in range(years):
            self.advance_year()
        return self

    def snapshot(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "seed": self.seed,
            "year": self.year,
            "sect": asdict(self.sect),
            "characters": {
                character_id: asdict(character)
                for character_id, character in self.characters.items()
            },
            "branches": {
                branch_id: asdict(branch)
                for branch_id, branch in self.branches.items()
            },
            "clans": {
                clan_id: asdict(clan) for clan_id, clan in self.clans.items()
            },
            "marriages": {
                marriage_id: asdict(marriage)
                for marriage_id, marriage in self.marriages.items()
            },
            "family_links": {
                link_id: asdict(link) for link_id, link in self.family_links.items()
            },
            "tan_tu": {
                group_id: asdict(group) for group_id, group in self.tan_tu.items()
            },
            "contracts": {
                branch_id: asdict(contract)
                for branch_id, contract in self.contracts.items()
            },
            "orders": {
                order_id: asdict(order) for order_id, order in self.orders.items()
            },
            "territories": {
                territory_id: asdict(territory)
                for territory_id, territory in self.territories.items()
            },
            "factions": {
                faction_id: asdict(faction)
                for faction_id, faction in self.factions.items()
            },
            "wars": {
                war_id: asdict(war) for war_id, war in self.wars.items()
            },
            "personal_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.personal_contracts.items()
            },
            "favors": {
                favor_id: asdict(favor) for favor_id, favor in self.favors.items()
            },
            "reputation_changes": {
                change_id: asdict(change)
                for change_id, change in self.reputation_changes.items()
            },
            "world_events": {
                event_id: asdict(event)
                for event_id, event in self.world_events.items()
            },
            "world_event_sequence": self.world_event_sequence,
            "legacies": {
                legacy_id: asdict(legacy)
                for legacy_id, legacy in self.legacies.items()
            },
            "parties": {
                party_id: asdict(party) for party_id, party in self.parties.items()
            },
            "party_sequence": self.party_sequence,
            "party_invitations": {
                invitation_id: asdict(invitation)
                for invitation_id, invitation in self.party_invitations.items()
            },
            "party_tasks": {
                task_id: asdict(task) for task_id, task in self.party_tasks.items()
            },
            "elder_seats": {
                seat_id: asdict(seat) for seat_id, seat in self.elder_seats.items()
            },
            "craft_recipes": {
                recipe_id: asdict(recipe)
                for recipe_id, recipe in self.craft_recipes.items()
            },
            "production_batches": {
                batch_id: asdict(batch)
                for batch_id, batch in self.production_batches.items()
            },
            "trade_routes": {
                route_id: asdict(route)
                for route_id, route in self.trade_routes.items()
            },
            "shipments": {
                shipment_id: asdict(shipment)
                for shipment_id, shipment in self.shipments.items()
            },
            "mercenary_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.mercenary_contracts.items()
            },
            "armies": {
                army_id: asdict(army) for army_id, army in self.armies.items()
            },
            "vassal_contracts": {
                contract_id: asdict(contract)
                for contract_id, contract in self.vassal_contracts.items()
            },
            "intelligence": deepcopy(self.intelligence),
            "random_state": self.random.getstate(),
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> Simulation:
        schema_version = data.get("schema_version", 1)
        if (
            not isinstance(schema_version, int)
            or isinstance(schema_version, bool)
            or schema_version < 1
        ):
            raise ValueError("Invalid snapshot schema version")
        if schema_version > SCHEMA_VERSION:
            raise ValueError(f"Unsupported snapshot schema version: {schema_version}")
        simulation = cls(Sect(**data["sect"]), seed=data.get("seed", 1))
        simulation.year = data["year"]
        for character_id, raw in data["characters"].items():
            values = dict(raw)
            values["memories"] = [
                Memory(**memory) for memory in values.get("memories", [])
            ]
            values["goals"] = [Goal(**goal) for goal in values.get("goals", [])]
            values["social_roles"] = [
                SocialRole(**role) for role in values.get("social_roles", [])
            ]
            simulation.characters[character_id] = Character(**values)
        simulation.branches = {
            branch_id: Branch(**raw)
            for branch_id, raw in data["branches"].items()
        }
        simulation.clans = {
            clan_id: Clan(**raw) for clan_id, raw in data["clans"].items()
        }
        simulation.marriages = {}
        for marriage_id, raw in data.get("marriages", {}).items():
            marriage = Marriage(**raw)
            if marriage.status == "active":
                if "character_consent" not in raw:
                    marriage.character_consent = True
                if "spouse_consent" not in raw:
                    marriage.spouse_consent = True
            simulation.marriages[marriage_id] = marriage
        simulation.family_links = {
            link_id: FamilyLink(**raw)
            for link_id, raw in data.get("family_links", {}).items()
        }
        simulation.tan_tu = {
            group_id: TanTu(**raw)
            for group_id, raw in data.get("tan_tu", {}).items()
        }
        simulation.contracts = {
            branch_id: Contract(**raw)
            for branch_id, raw in data["contracts"].items()
        }
        simulation.orders = {
            order_id: Order(**raw)
            for order_id, raw in data.get("orders", {}).items()
        }
        simulation.territories = {
            territory_id: Territory(**raw)
            for territory_id, raw in data.get("territories", {}).items()
        }
        simulation.factions = {
            faction_id: Faction(**raw)
            for faction_id, raw in data.get("factions", {}).items()
        }
        simulation.wars = {
            war_id: War(**raw) for war_id, raw in data.get("wars", {}).items()
        }
        simulation.personal_contracts = {
            contract_id: PersonalContract(**raw)
            for contract_id, raw in data.get("personal_contracts", {}).items()
        }
        simulation.favors = {
            favor_id: Favor(**raw)
            for favor_id, raw in data.get("favors", {}).items()
        }
        simulation.reputation_changes = {
            change_id: ReputationChange(**raw)
            for change_id, raw in data.get("reputation_changes", {}).items()
        }
        simulation.world_events = {
            event_id: WorldEvent(**raw)
            for event_id, raw in data.get("world_events", {}).items()
        }
        stored_sequence = data.get("world_event_sequence", 0)
        if (
            not isinstance(stored_sequence, int)
            or isinstance(stored_sequence, bool)
            or stored_sequence < 0
        ):
            raise ValueError("Invalid world event sequence")
        simulation.world_event_sequence = max(
            stored_sequence, simulation._world_event_id_ceiling()
        )
        while len(simulation.world_events) > WORLD_EVENT_LIMIT:
            del simulation.world_events[next(iter(simulation.world_events))]
        simulation.sect.history = simulation.sect.history[-HISTORY_LIMIT:]
        simulation.legacies = {
            legacy_id: PersonalLegacy(**raw)
            for legacy_id, raw in data.get("legacies", {}).items()
        }
        simulation.parties = {
            party_id: Party(**raw)
            for party_id, raw in data.get("parties", {}).items()
        }
        simulation.party_invitations = {
            invitation_id: PartyInvitation(**raw)
            for invitation_id, raw in data.get("party_invitations", {}).items()
        }
        simulation.party_tasks = {
            task_id: PartyTask(**raw)
            for task_id, raw in data.get("party_tasks", {}).items()
        }
        simulation.party_sequence = max(
            data.get("party_sequence", 0), simulation._party_id_ceiling()
        )
        simulation.elder_seats = {
            seat_id: ElderSeat(**raw)
            for seat_id, raw in data.get("elder_seats", {}).items()
        }
        simulation.craft_recipes = {
            recipe_id: CraftRecipe(**raw)
            for recipe_id, raw in data.get("craft_recipes", {}).items()
        }
        simulation.production_batches = {
            batch_id: ProductionBatch(**raw)
            for batch_id, raw in data.get("production_batches", {}).items()
        }
        simulation.trade_routes = {
            route_id: TradeRoute(**raw)
            for route_id, raw in data.get("trade_routes", {}).items()
        }
        simulation.shipments = {
            shipment_id: Shipment(**raw)
            for shipment_id, raw in data.get("shipments", {}).items()
        }
        simulation.mercenary_contracts = {
            contract_id: MercenaryContract(**raw)
            for contract_id, raw in data.get("mercenary_contracts", {}).items()
        }
        simulation.armies = {
            army_id: Army(**raw)
            for army_id, raw in data.get("armies", {}).items()
        }
        simulation.vassal_contracts = {
            contract_id: VassalContract(**raw)
            for contract_id, raw in data.get("vassal_contracts", {}).items()
        }
        simulation.intelligence = deepcopy(data.get("intelligence", {}))
        simulation.random.setstate(_tupleize(data["random_state"]))
        return simulation

    def save(self, path: str | Path) -> None:
        target = Path(path)
        payload = json.dumps(self.snapshot(), ensure_ascii=False, indent=2)
        backup = target.with_name(target.name + ".bak")
        if target.exists():
            shutil.copy2(target, backup)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, target)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)

    @classmethod
    def load(cls, path: str | Path) -> Simulation:
        target = Path(path)
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            backup = target.with_name(target.name + ".bak")
            if not backup.exists():
                raise
            data = json.loads(backup.read_text(encoding="utf-8"))
        return cls.from_snapshot(data)
