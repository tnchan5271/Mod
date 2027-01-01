from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..kernel.math import clamp as _clamp


class IntelligenceMixin:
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
