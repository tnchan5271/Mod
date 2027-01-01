from __future__ import annotations

from ..kernel.constants import REPUTATION_DIMENSIONS, TITLE_REQUIREMENTS
from ..kernel.math import clamp as _clamp
from .models import Character, ReputationChange


class ReputationMixin:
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
