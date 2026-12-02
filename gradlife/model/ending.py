"""엔딩과 판정."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .condition import Condition
from .errors import DataError

if TYPE_CHECKING:
    from .context import GameContext


@dataclass
class Ending:
    id: str
    condition: Condition
    title: str
    text: str


class EndingJudge:
    """등록된 순서대로 조건을 검사해 처음 맞는 엔딩을 고른다.

    마지막 엔딩의 조건을 true로 두면 기본 엔딩이 된다.
    """

    def __init__(self) -> None:
        self.endings: list[Ending] = []

    def add(self, ending: Ending) -> None:
        self.endings.append(ending)

    def decide(self, ctx: "GameContext") -> Ending:
        for ending in self.endings:
            if ending.condition.evaluate(ctx):
                return ending
        raise DataError("조건이 맞는 엔딩이 없습니다. 마지막 엔딩의 조건을 true로 두세요.")
