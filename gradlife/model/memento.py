"""[Memento] 게임 상태 스냅샷과 그 보관자."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from .stats import StatType


class Phase(Enum):
    PLANNING = "planning"
    SCENE = "scene"


@dataclass(frozen=True)
class GameMemento:
    """어느 한 시점의 게임 상태.

    Game(Originator)만 만들고 복원한다. SaveManager(Caretaker)는 내용을
    들여다보지 않고 보관하거나 파일로 옮기기만 한다.
    """

    week: int
    stats: dict[StatType, int]            # 관찰자 목록은 빼고 값만
    affection: dict[str, int]
    flags: frozenset[str]
    fired_events: frozenset[str]
    phase: Phase = Phase.PLANNING
    scene_id: str = ""                    # 씬 도중이었다면 어느 씬의
    node_id: str = ""                     # 어느 노드였는지
    pending_scenes: tuple[str, ...] = field(default_factory=tuple)   # 아직 재생 안 한 씬

    def to_dict(self) -> dict:
        return {
            "week": self.week,
            "stats": {stat.value: value for stat, value in self.stats.items()},
            "affection": dict(self.affection),
            "flags": sorted(self.flags),
            "fired_events": sorted(self.fired_events),
            "phase": self.phase.value,
            "scene_id": self.scene_id,
            "node_id": self.node_id,
            "pending_scenes": list(self.pending_scenes),
        }

    @staticmethod
    def from_dict(data: dict) -> "GameMemento":
        """형식이 맞지 않으면 KeyError, ValueError, TypeError 중 하나가 난다."""
        stats = {stat: int(data["stats"][stat.value]) for stat in StatType}
        return GameMemento(
            week=int(data["week"]),
            stats=stats,
            affection={str(k): int(v) for k, v in data["affection"].items()},
            flags=frozenset(str(f) for f in data["flags"]),
            fired_events=frozenset(str(e) for e in data["fired_events"]),
            phase=Phase(data["phase"]),
            scene_id=str(data["scene_id"]),
            node_id=str(data["node_id"]),
            pending_scenes=tuple(str(s) for s in data["pending_scenes"]),
        )


class SaveManager:
    """[Caretaker] 되감기용 체크포인트 스택과 저장 파일을 관리한다."""

    MAX_CHECKPOINTS = 64

    def __init__(self) -> None:
        self._checkpoints: list[GameMemento] = []

    def push_checkpoint(self, memento: GameMemento) -> None:
        if len(self._checkpoints) >= self.MAX_CHECKPOINTS:
            self._checkpoints.pop(0)
        self._checkpoints.append(memento)

    @property
    def checkpoint_count(self) -> int:
        return len(self._checkpoints)

    def pop_checkpoint(self) -> GameMemento:
        return self._checkpoints.pop()

    def clear(self) -> None:
        self._checkpoints.clear()

    def save_to_file(self, memento: GameMemento, path: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8") as file:
                json.dump(memento.to_dict(), file, ensure_ascii=False, indent=2)
            return True
        except OSError:
            return False

    def load_from_file(self, path: str) -> GameMemento | None:
        """파일이 없거나 손상됐으면 None."""
        try:
            with open(path, encoding="utf-8") as file:
                return GameMemento.from_dict(json.load(file))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
