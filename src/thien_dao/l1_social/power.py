from __future__ import annotations

from typing import Any

from ..kernel.constants import ISSUE_WEIGHTS
from .models import Character


class PowerMixin:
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
