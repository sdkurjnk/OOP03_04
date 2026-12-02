"""조건, 효과, 행동, 대화 노드가 공통으로 보는 게임 세계."""
from __future__ import annotations

from dataclasses import dataclass

from .character import Character, create_cast
from .stats import ChangeObserver, Observable, Stats, StatType

class Player:
    def __init__(self) -> None:
        self.stats = Stats()


@dataclass(frozen=True)
class ContextState:
    """[Memento] GameContext의 값만 담은 스냅샷. 관찰자 목록은 담지 않는다."""
    week: int
    stats: dict[StatType, int]
    affection: dict[str, int]   # 인물 id → 호감도
    flags: frozenset[str]


class GameContext(Observable):
    """플레이어, 인물, 주차, 플래그를 한데 묶는다.

    플레이어만 넘기면 호감도나 주차를 볼 수 없으므로, 조건과 효과는
    항상 이 객체를 받는다.
    """

    TOTAL_WEEKS = 16

    def __init__(self) -> None:
        super().__init__()
        self.player = Player()
        self.characters: list[Character] = create_cast()
        self._week = 1
        self._flags: set[str] = set()
        for character in self.characters:
            # 인물은 주차와 플래그 변화만 구독한다(교수는 마감 주간에 태도가 바뀐다).
            Observable.add_observer(self, character)

    @property
    def stats(self) -> Stats:
        return self.player.stats

    def find_character(self, char_id: str) -> Character | None:
        for character in self.characters:
            if character.id == char_id:
                return character
        return None

    @property
    def week(self) -> int:
        return self._week

    def set_week(self, week: int) -> None:
        if week == self._week:
            return
        self._week = week
        self._notify(lambda observer: observer.on_week_changed(week))

    def has_flag(self, flag: str) -> bool:
        return flag in self._flags

    def set_flag(self, flag: str) -> None:
        if flag in self._flags:
            return
        self._flags.add(flag)
        self._notify(lambda observer: observer.on_flag_changed(flag))

    def clear_flag(self, flag: str) -> None:
        if flag not in self._flags:
            return
        self._flags.discard(flag)
        self._notify(lambda observer: observer.on_flag_changed(flag))

    @property
    def flags(self) -> frozenset[str]:
        return frozenset(self._flags)

    def save_state(self) -> ContextState:
        return ContextState(
            week=self._week,
            stats=self.stats.snapshot(),
            affection={character.id: character.affection for character in self.characters},
            flags=frozenset(self._flags),
        )

    def restore_state(self, state: ContextState) -> None:
        """값은 알리지 않고 되돌린다. 주차만 다시 알려서 주차에 따른 태도(교수의 전략)를 맞춘다."""
        self._week = state.week
        self._flags = set(state.flags)
        self.stats.restore(state.stats)
        for character in self.characters:
            if character.id in state.affection:
                character.restore_affection(state.affection[character.id])
        self._notify(lambda observer: observer.on_week_changed(state.week))

    def add_observer(self, observer: ChangeObserver) -> None:
        """스탯, 모든 인물, 주차, 플래그 변화를 한 번에 구독한다."""
        super().add_observer(observer)
        self.stats.add_observer(observer)
        for character in self.characters:
            character.add_observer(observer)
