"""조건, 효과, 행동, 대화 노드가 공통으로 보는 게임 세계."""
from __future__ import annotations

from .character import Character, create_cast
from .stats import ChangeObserver, Stats


class Player:
    def __init__(self) -> None:
        self.stats = Stats()


class GameContext:
    """플레이어, 인물, 주차, 플래그를 한데 묶는다.

    플레이어만 넘기면 호감도나 주차를 볼 수 없으므로, 조건과 효과는
    항상 이 객체를 받는다.
    """

    TOTAL_WEEKS = 16

    def __init__(self) -> None:
        self.player = Player()
        self.characters: list[Character] = create_cast()
        self._week = 1
        self._flags: set[str] = set()
        self._observers: list[ChangeObserver] = []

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
        for observer in self._observers:
            observer.on_week_changed(week)

    def has_flag(self, flag: str) -> bool:
        return flag in self._flags

    def set_flag(self, flag: str) -> None:
        if flag in self._flags:
            return
        self._flags.add(flag)
        for observer in self._observers:
            observer.on_flag_changed(flag)

    def clear_flag(self, flag: str) -> None:
        if flag not in self._flags:
            return
        self._flags.discard(flag)
        for observer in self._observers:
            observer.on_flag_changed(flag)

    @property
    def flags(self) -> frozenset[str]:
        return frozenset(self._flags)

    def restore(self, week: int, flags: frozenset[str]) -> None:
        """메멘토 복원용: 통지하지 않는다."""
        self._week = week
        self._flags = set(flags)

    def add_observer(self, observer: ChangeObserver) -> None:
        """스탯, 모든 인물, 주차, 플래그 변화를 한 번에 구독한다."""
        self._observers.append(observer)
        self.stats.add_observer(observer)
        for character in self.characters:
            character.add_observer(observer)
