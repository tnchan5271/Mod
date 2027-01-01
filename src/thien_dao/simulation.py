from __future__ import annotations

import json
import random
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import ISSUE_WEIGHTS, Branch, Character, Clan, Contract, Memory, Sect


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
        self.contracts: dict[str, Contract] = {}

    def _score(self, character: Character, issue: str) -> float:
        weights = ISSUE_WEIGHTS[issue]
        return sum(
            character.power.get(source, 0.0) * weight
            for source, weight in weights.items()
        )

    def influence(self, issue: str) -> dict[str, float]:
        scores = {
            character.id: self._score(character, issue)
            for character in self.characters.values()
            if character.is_active(self.year)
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
            delivered = min(contract.production_obligation, branch.inventory["pill"])
            if delivered <= 0:
                continue
            branch.inventory["pill"] -= delivered
            self.transact(delivered * 2, f"{branch.name} delivered pills", leader.id)

    def collect_tribute(self) -> None:
        for branch in self.branches.values():
            leader = self.characters.get(branch.leader_id)
            if leader is None or not leader.is_active(self.year):
                continue
            branch.treasury += 10 + leader.administration // 5
            contract = self.contracts.get(branch.id)
            if contract is None:
                continue
            rate = max(0.0, min(1.0, contract.tribute_rate))
            tribute = int(branch.treasury * rate)
            if tribute <= 0:
                continue
            branch.treasury -= tribute
            self.transact(tribute, f"{branch.name} paid tribute", leader.id)

    def update_politics(self) -> None:
        for character in list(self.characters.values()):
            if not character.is_active(self.year):
                continue
            contract = (
                self.contracts.get(character.branch_id)
                if character.branch_id
                else None
            )
            pressure = 0
            if contract is not None:
                pressure += int(max(0.0, contract.tribute_rate) * 40)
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
        self.produce()
        self.collect_tribute()
        self.update_politics()

    def run_years(self, years: int) -> Simulation:
        if years < 0:
            raise ValueError("Years cannot be negative")
        for _ in range(years):
            self.advance_year()
        return self

    def snapshot(self) -> dict[str, Any]:
        return {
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
            "contracts": {
                branch_id: asdict(contract)
                for branch_id, contract in self.contracts.items()
            },
            "random_state": self.random.getstate(),
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> Simulation:
        simulation = cls(Sect(**data["sect"]), seed=data.get("seed", 1))
        simulation.year = data["year"]
        for character_id, raw in data["characters"].items():
            values = dict(raw)
            values["memories"] = [Memory(**memory) for memory in values["memories"]]
            simulation.characters[character_id] = Character(**values)
        simulation.branches = {
            branch_id: Branch(**raw)
            for branch_id, raw in data["branches"].items()
        }
        simulation.clans = {
            clan_id: Clan(**raw) for clan_id, raw in data["clans"].items()
        }
        simulation.contracts = {
            branch_id: Contract(**raw)
            for branch_id, raw in data["contracts"].items()
        }
        simulation.random.setstate(_tupleize(data["random_state"]))
        return simulation

    def save(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.snapshot(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> Simulation:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_snapshot(data)
