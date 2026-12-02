"""[Command] 한 주 일정에 담기는 행동들."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TYPE_CHECKING

from .stats import StatType

if TYPE_CHECKING:
    from .context import GameContext


class ActionKind(Enum):
    """행동의 성격.

    인물의 반응 전략은 구체 클래스가 아니라 이 성격을 보고 반응하므로,
    새 행동 클래스를 추가해도 전략 코드를 고칠 필요가 없다(개방-폐쇄 원칙).
    """

    WORK = auto()
    SERVICE = auto()
    SOCIAL = auto()
    REST = auto()


@dataclass
class ActionResult:
    """행동 하나를 실행한 결과. 인물들이 이 결과를 보고 반응한다."""

    action_id: str
    action_name: str
    kind: ActionKind
    intensity: int
    delta: dict[StatType, int]                      # 스탯별 실제 변화량
    notes: list[str] = field(default_factory=list)  # 실행 중 생긴 한 줄 사건


class Action(ABC):
    id: str = ""
    name: str = ""
    summary: str = ""
    kind: ActionKind = ActionKind.WORK
    intensity: int = 1

    def execute(self, ctx: "GameContext") -> ActionResult:
        """템플릿 메서드: 실행 전후 스탯을 비교해 결과를 만들어 준다."""
        before = ctx.stats.snapshot()
        notes: list[str] = []
        self._perform(ctx, notes)
        after = ctx.stats.snapshot()
        delta = {stat: after[stat] - before[stat] for stat in StatType}
        return ActionResult(self.id, self.name, self.kind, self.intensity, delta, notes)

    @abstractmethod
    def _perform(self, ctx: "GameContext", notes: list[str]) -> None:
        ...

    @staticmethod
    def _exhausted(ctx: "GameContext") -> bool:
        """체력이 바닥나 효율이 떨어지는 상태인가."""
        return ctx.stats.get(StatType.STAMINA) < 20


class ResearchAction(Action):
    id, name, kind = "research", "연구", ActionKind.WORK
    summary = "연구력 +6 · 멘탈 -5 · 체력 -8"

    def _perform(self, ctx, notes):
        gain = 6
        if self._exhausted(ctx):
            gain //= 2
            notes.append("몸이 따라주지 않아 실험이 절반밖에 진행되지 않았다.")
        ctx.stats.change(StatType.RESEARCH, gain)
        ctx.stats.change(StatType.MENTAL, -5)
        ctx.stats.change(StatType.STAMINA, -8)


class WriteAction(Action):
    id, name, kind = "write", "논문 작성", ActionKind.WORK
    summary = "논문 +(4 + 연구력/8) · 멘탈 -7 · 체력 -6"

    def _perform(self, ctx, notes):
        gain = 4 + ctx.stats.get(StatType.RESEARCH) // 8
        if self._exhausted(ctx):
            gain //= 2
            notes.append("졸면서 쓴 문단을 절반은 지워야 했다.")
        ctx.stats.change(StatType.PAPER, gain)
        ctx.stats.change(StatType.MENTAL, -7)
        ctx.stats.change(StatType.STAMINA, -6)


class TAAction(Action):
    id, name, kind = "ta", "조교 업무", ActionKind.SERVICE
    summary = "연구력 +1 · 멘탈 -4 · 체력 -5 · 교수와 막내가 좋아함"

    def _perform(self, ctx, notes):
        ctx.stats.change(StatType.RESEARCH, 1)
        ctx.stats.change(StatType.MENTAL, -4)
        ctx.stats.change(StatType.STAMINA, -5)
        notes.append("학부생 과제 60개를 채점했다.")


class RestAction(Action):
    id, name, kind = "rest", "휴식", ActionKind.REST
    summary = "멘탈 +12 · 체력 +18"

    def _perform(self, ctx, notes):
        ctx.stats.change(StatType.MENTAL, 12)
        ctx.stats.change(StatType.STAMINA, 18)


class DinnerAction(Action):
    id, name, kind = "dinner", "회식", ActionKind.SOCIAL
    intensity = 2
    summary = "멘탈 +6 · 체력 -7 · 사람들과 크게 가까워짐"

    def _perform(self, ctx, notes):
        ctx.stats.change(StatType.MENTAL, 6)
        ctx.stats.change(StatType.STAMINA, -7)
        notes.append("2차까지 끌려갔다.")


class CoffeeAction(Action):
    id, name, kind = "coffee", "커피 사다 주기", ActionKind.SOCIAL
    summary = "멘탈 +3 · 체력 -2 · 사람들과 조금 가까워짐"

    def _perform(self, ctx, notes):
        ctx.stats.change(StatType.MENTAL, 3)
        ctx.stats.change(StatType.STAMINA, -2)


class ActionCatalog:
    """고를 수 있는 행동 목록. 새 행동은 여기에 한 줄만 등록하면 된다."""

    def __init__(self) -> None:
        self.actions: list[Action] = [
            ResearchAction(),
            WriteAction(),
            TAAction(),
            RestAction(),
            DinnerAction(),
            CoffeeAction(),
        ]


class WeekPlan:
    """[Command] 한 주의 일정 큐. 실행 전까지는 담았던 행동을 취소할 수 있다."""

    SLOTS = 2

    def __init__(self) -> None:
        self.items: list[Action] = []

    @property
    def full(self) -> bool:
        return len(self.items) >= self.SLOTS

    def add(self, action: Action) -> bool:
        if self.full:
            return False
        self.items.append(action)
        return True

    def undo(self) -> bool:
        if not self.items:
            return False
        self.items.pop()
        return True
