"""조건이 맞으면 씬을 여는 이벤트와 그 관리자(Observer)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .condition import Condition
from .stats import ChangeObserver

if TYPE_CHECKING:
    from .context import GameContext


class GameEvent:
    def __init__(self, event_id: str, priority: int, once: bool, condition: Condition,
                 scene_id: str) -> None:
        self.id = event_id
        self.priority = priority
        self.once = once
        self.scene_id = scene_id
        self._condition = condition

    def is_triggered(self, ctx: "GameContext") -> bool:
        return self._condition.evaluate(ctx)

    def validate(self, ctx: "GameContext") -> None:
        self._condition.validate(ctx)


class EventManager(ChangeObserver):
    """[Observer] 변화가 생겼다는 사실만 기억해 둔다.

    조건 검사는 게임이 "이벤트 확인 단계"에서 collect()를 부를 때 한 번에 한다.
    그래서 행동 하나가 스탯을 여러 번 바꿔도 이벤트가 중복으로 터지지 않는다.
    """

    def __init__(self) -> None:
        self._events: list[GameEvent] = []   # 우선순위 내림차순으로 유지
        self._fired: set[str] = set()        # 이미 발생한 1회성 이벤트
        self._dirty = True

    def add(self, event: GameEvent) -> None:
        self._events.append(event)
        self._events.sort(key=lambda e: -e.priority)   # 안정 정렬

    @property
    def events(self) -> list[GameEvent]:
        return list(self._events)

    def on_stat_changed(self, stat, old, new):
        self._dirty = True

    def on_affection_changed(self, character, old, new):
        self._dirty = True

    def on_week_changed(self, week):
        self._dirty = True

    def on_flag_changed(self, flag):
        self._dirty = True

    def collect(self, ctx: "GameContext") -> list[str]:
        """조건을 만족한 이벤트의 씬 id를 우선순위 순으로 돌려준다."""
        if not self._dirty:
            return []
        self._dirty = False
        scenes = []
        for event in self._events:
            if event.once and event.id in self._fired:
                continue
            if not event.is_triggered(ctx):
                continue
            if event.once:
                self._fired.add(event.id)
            scenes.append(event.scene_id)
        return scenes

    @property
    def fired(self) -> frozenset[str]:
        return frozenset(self._fired)

    def restore_fired(self, fired: frozenset[str]) -> None:
        self._fired = set(fired)
        self._dirty = True

    def reset(self) -> None:
        self._fired.clear()
        self._dirty = True
