"""저장 파일(JSON) 읽기와 쓰기."""
from __future__ import annotations

import json

from ..model.context import ContextState, GameContext
from ..model.memento import GameMemento, Phase
from ..model.stats import StatType


class SaveFile:
    """[Caretaker] 저장 파일 하나. GameMemento를 JSON으로 옮기고 되읽는다."""

    def __init__(self, path: str) -> None:
        self.path = path

    def save(self, memento: GameMemento) -> bool:
        try:
            with open(self.path, "w", encoding="utf-8") as file:
                json.dump(_to_dict(memento), file, ensure_ascii=False, indent=2)
            return True
        except OSError:
            return False

    def load(self) -> GameMemento | None:
        """파일이 없거나, 손상됐거나, 주차가 범위를 벗어나면 None."""
        try:
            with open(self.path, encoding="utf-8") as file:
                memento = _from_dict(json.load(file))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        if not 1 <= memento.context.week <= GameContext.TOTAL_WEEKS:
            return None
        return memento


def _to_dict(memento: GameMemento) -> dict:
    context = memento.context
    return {
        "week": context.week,
        "stats": {stat.value: value for stat, value in context.stats.items()},
        "affection": dict(context.affection),
        "flags": sorted(context.flags),
        "fired_events": sorted(memento.fired_events),
        "phase": memento.phase.value,
        "scene_id": memento.scene_id,
        "node_id": memento.node_id,
        "pending_scenes": list(memento.pending_scenes),
    }


def _from_dict(data: dict) -> GameMemento:
    """형식이 맞지 않으면 KeyError, ValueError, TypeError 중 하나가 난다."""
    context = ContextState(
        week=int(data["week"]),
        stats={stat: int(data["stats"][stat.value]) for stat in StatType},
        affection={str(k): int(v) for k, v in data["affection"].items()},
        flags=frozenset(str(f) for f in data["flags"]),
    )
    return GameMemento(
        context=context,
        fired_events=frozenset(str(e) for e in data["fired_events"]),
        pending_scenes=tuple(str(s) for s in data["pending_scenes"]),
        phase=Phase(data["phase"]),
        scene_id=str(data["scene_id"]),
        node_id=str(data["node_id"]),
    )