"""플레이어 스탯과 변화 통지(Observer)."""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from .character import Character


class StatType(Enum):
    RESEARCH = "research"
    MENTAL = "mental"
    STAMINA = "stamina"
    PAPER = "paper"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    StatType.RESEARCH: "연구력",
    StatType.MENTAL: "멘탈",
    StatType.STAMINA: "체력",
    StatType.PAPER: "논문 진척도",
}


def parse_stat(key: str) -> StatType | None:
    """데이터 파일에서 쓰는 키(research 등)를 StatType으로. 없으면 None."""
    for stat in StatType:
        if stat.value == key:
            return stat
    return None


class ChangeObserver:
    """[Observer] 게임 상태 변화를 통지받는 인터페이스.

    스탯뿐 아니라 호감도, 주차, 플래그 변화도 같은 경로로 전달한다.
    필요한 메서드만 재정의하면 된다.
    """

    def on_stat_changed(self, stat: StatType, old: int, new: int) -> None:
        pass

    def on_affection_changed(self, character: "Character", old: int, new: int) -> None:
        pass

    def on_week_changed(self, week: int) -> None:
        pass

    def on_flag_changed(self, flag: str) -> None:
        pass


class Observable:
    """[Observer] 관찰자 목록을 들고 변화를 알린다. 알리는 쪽(Stats, Character, GameContext)이 상속한다."""

    def __init__(self) -> None:
        self._observers: list[ChangeObserver] = []

    def add_observer(self, observer: ChangeObserver) -> None:
        self._observers.append(observer)

    def _notify(self, call: Callable[[ChangeObserver], None]) -> None:
        for observer in self._observers:
            call(observer)


class BoundedValue:
    """항상 low~high 사이로 유지되는 정수. 스탯과 호감도가 쓴다."""

    def __init__(self, value: int, low: int, high: int) -> None:
        self.low, self.high = low, high
        self._value = self._clamp(value)

    @property
    def value(self) -> int:
        return self._value

    def add(self, amount: int) -> tuple[int, int]:
        """범위 안에서 더하고 (이전 값, 새 값)을 돌려준다."""
        old = self._value
        self._value = self._clamp(old + amount)
        return old, self._value

    def set(self, value: int) -> None:
        self._value = self._clamp(value)

    def _clamp(self, value: int) -> int:
        return max(self.low, min(self.high, value))


class Stats(Observable):
    """플레이어의 네 가지 스탯. 값은 항상 0~100으로 유지된다."""

    MIN = 0
    MAX = 100
    LOW = 25 # 이 값 이하면 위험 표시
    VITAL = (StatType.MENTAL, StatType.STAMINA)   # 0이 되면 쓰러지는 스탯
    INITIAL = {
        StatType.RESEARCH: 20,
        StatType.MENTAL: 70,
        StatType.STAMINA: 70,
        StatType.PAPER: 0,
    }

    def __init__(self) -> None:
        super().__init__()
        self._values = {stat: BoundedValue(value, self.MIN, self.MAX)
                        for stat, value in self.INITIAL.items()}

    def get(self, stat: StatType) -> int:
        return self._values[stat].value

    def is_low(self, stat: StatType) -> bool:
        """쓰러질 수 있는 스탯이 위험 수준인가."""
        return stat in self.VITAL and self.get(stat) <= self.LOW

    @property
    def collapsed(self) -> bool:
        """쓰러질 수 있는 스탯 중 하나라도 바닥났는가."""
        return any(self.get(stat) <= self.MIN for stat in self.VITAL)

    def change(self, stat: StatType, amount: int) -> None:
        """범위를 맞춘 뒤, 실제로 바뀌었을 때만 관찰자에게 통지한다."""
        old, new = self._values[stat].add(amount)
        if new != old:
            self._notify(lambda observer: observer.on_stat_changed(stat, old, new))

    def snapshot(self) -> dict[StatType, int]:
        """관찰자 목록을 뺀 값만 복사해 돌려준다(메멘토용)."""
        return {stat: bounded.value for stat, bounded in self._values.items()}

    def restore(self, values: dict[StatType, int]) -> None:
        """메멘토 복원용: 통지하지 않는다."""
        for stat, value in values.items():
            self._values[stat].set(value)
