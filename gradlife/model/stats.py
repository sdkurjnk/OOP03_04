"""플레이어 스탯과 변화 통지(Observer) 인터페이스."""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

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


class Stats:
    """플레이어의 네 가지 스탯. 값은 항상 0~100으로 유지된다."""

    MIN = 0
    MAX = 100
    INITIAL = {
        StatType.RESEARCH: 20,
        StatType.MENTAL: 70,
        StatType.STAMINA: 70,
        StatType.PAPER: 0,
    }

    def __init__(self) -> None:
        self._values: dict[StatType, int] = dict(self.INITIAL)
        self._observers: list[ChangeObserver] = []

    def get(self, stat: StatType) -> int:
        return self._values[stat]

    def change(self, stat: StatType, amount: int) -> None:
        """범위를 맞춘 뒤, 실제로 바뀌었을 때만 관찰자에게 통지한다."""
        old = self._values[stat]
        new = max(self.MIN, min(self.MAX, old + amount))
        if new == old:
            return
        self._values[stat] = new
        for observer in self._observers:
            observer.on_stat_changed(stat, old, new)

    def snapshot(self) -> dict[StatType, int]:
        """관찰자 목록을 뺀 값만 복사해 돌려준다(메멘토용)."""
        return dict(self._values)

    def restore(self, values: dict[StatType, int]) -> None:
        """메멘토 복원용: 통지하지 않는다."""
        self._values = dict(values)

    def add_observer(self, observer: ChangeObserver) -> None:
        self._observers.append(observer)
