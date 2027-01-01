from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.math import clamp as _clamp
from .models import Character, Goal, Memory, PersonalLegacy


class MemoryMixin:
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
