"""[Memento] 게임 상태 스냅샷과 되감기용 보관자."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

from .context import ContextState


class Phase(Enum):
    PLANNING = "planning"
    SCENE = "scene"


@dataclass(frozen=True)
class GameMemento:
    """어느 한 시점의 게임 상태.

    TurnManager(Originator)만 만들고 복원한다. CheckpointHistory와 SaveFile(Caretaker)은
    내용을 들여다보지 않고 보관하거나 파일로 옮기기만 한다.
    """

    context: ContextState                 # 주차, 스탯, 호감도, 플래그
    fired_events: frozenset[str]
    pending_scenes: tuple[str, ...]       # 아직 재생 안 한 씬
    phase: Phase = Phase.PLANNING
    scene_id: str = ""                    # 씬 도중이었다면 어느 씬의
    node_id: str = ""                     # 어느 노드였는지


class CheckpointHistory:
    """[Caretaker] 되감기용 체크포인트. 가득 차면 가장 오래된 것부터 버린다."""

    MAX_CHECKPOINTS = 64

    def __init__(self) -> None:
        self._mementos: deque[GameMemento] = deque(maxlen=self.MAX_CHECKPOINTS)

    def push(self, memento: GameMemento) -> None:
        self._mementos.append(memento)

    def rewind(self, skip_current: int) -> GameMemento | None:
        """최근 체크포인트 skip_current개를 버리고 그 앞의 것을 꺼낸다. 없으면 None."""
        if len(self._mementos) <= skip_current:
            return None
        for _ in range(skip_current):
            self._mementos.pop()
        return self._mementos.pop()

    def clear(self) -> None:
        self._mementos.clear()
        