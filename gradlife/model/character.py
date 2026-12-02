"""연구실 인물과 반응 전략(Strategy)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .action import ActionKind, ActionResult
from .stats import ChangeObserver, StatType

if TYPE_CHECKING:
    from .context import GameContext


# ── [Strategy] 행동 결과를 보고 호감도 변화량을 정하는 규칙 ──────────


class ReactionStrategy(ABC):
    label: str = ""

    @abstractmethod
    def calc_delta(self, result: ActionResult, ctx: "GameContext") -> int:
        ...


class AchievementReaction(ReactionStrategy):
    """성과를 보는 교수의 평소 태도."""

    label = "평소"

    def calc_delta(self, result, ctx):
        if result.kind is ActionKind.WORK:
            return 3 if result.delta[StatType.PAPER] > 0 else 1
        if result.kind is ActionKind.SERVICE:
            return 2
        if result.kind is ActionKind.SOCIAL:
            return 1
        return 0


class DeadlineReaction(ReactionStrategy):
    """마감 주간의 교수. 같은 행동에도 훨씬 날카롭게 반응한다."""

    label = "마감 예민"

    def calc_delta(self, result, ctx):
        if result.kind is ActionKind.WORK:
            return 5 if result.delta[StatType.PAPER] > 0 else 1
        if result.kind is ActionKind.SOCIAL:
            return -2
        if result.kind is ActionKind.REST:
            return -3
        return 0


class SocialReaction(ReactionStrategy):
    """같이 어울려 주는 사람을 좋아한다."""

    label = "친화"

    def calc_delta(self, result, ctx):
        if result.kind is ActionKind.SOCIAL:
            return 3 * result.intensity
        if result.kind is ActionKind.SERVICE:
            return 1
        return 0


class CompetitiveReaction(ReactionStrategy):
    """내가 앞서 나가면 견제한다."""

    label = "경쟁"

    def calc_delta(self, result, ctx):
        if result.kind is ActionKind.WORK:
            return -2 if ctx.stats.get(StatType.RESEARCH) > 50 else 0
        if result.kind is ActionKind.SOCIAL:
            return 2 * result.intensity
        if result.kind is ActionKind.REST:
            return 1
        return 0


class CaringReaction(ReactionStrategy):
    """자기 일을 덜어 주는 사람을 따른다."""

    label = "의지"

    def calc_delta(self, result, ctx):
        if result.kind is ActionKind.SERVICE:
            return 3
        if result.kind is ActionKind.SOCIAL:
            return 2 * result.intensity
        return 0


# ── 인물 ────────────────────────────────────────────────────────


class Character(ABC):
    """연구실 인물.

    호감도 계산은 전략에 맡기고, 서브클래스는 인물 고유의 말투(comment)와
    주차에 따른 태도 변화(on_week_start)를 담당한다.
    """

    MIN_AFFECTION = 0
    MAX_AFFECTION = 100
    role: str = ""

    def __init__(self, char_id: str, name: str, affection: int,
                 strategy: ReactionStrategy) -> None:
        self.id = char_id
        self.name = name
        self._affection = affection
        self._strategy = strategy
        self._observers: list[ChangeObserver] = []

    @property
    def affection(self) -> int:
        return self._affection

    @property
    def strategy(self) -> ReactionStrategy:
        return self._strategy

    def react(self, result: ActionResult, ctx: "GameContext") -> int:
        """행동 결과에 반응하고 실제 호감도 변화량을 돌려준다."""
        before = self._affection
        self.change_affection(self._strategy.calc_delta(result, ctx))
        return self._affection - before

    def change_affection(self, amount: int) -> None:
        old = self._affection
        new = max(self.MIN_AFFECTION, min(self.MAX_AFFECTION, old + amount))
        if new == old:
            return
        self._affection = new
        for observer in self._observers:
            observer.on_affection_changed(self, old, new)

    def restore_affection(self, value: int) -> None:
        """메멘토 복원용: 통지하지 않는다."""
        self._affection = value

    def add_observer(self, observer: ChangeObserver) -> None:
        self._observers.append(observer)

    @abstractmethod
    def comment(self, delta: int) -> str:
        """호감도가 delta만큼 변했을 때 던지는 한마디."""

    def on_week_start(self, week: int) -> None:
        """주가 시작될 때 불린다. 태도가 바뀌는 인물만 재정의한다."""


class Professor(Character):
    role = "지도교수"
    DEADLINE_WEEKS = (7, 8, 15, 16)

    def __init__(self) -> None:
        super().__init__("professor", "강 교수", 30, AchievementReaction())

    def on_week_start(self, week: int) -> None:
        # 실행 중에 전략을 교체한다: 마감 주간에는 예민해진다.
        deadline = week in self.DEADLINE_WEEKS
        if deadline and not isinstance(self._strategy, DeadlineReaction):
            self._strategy = DeadlineReaction()
        elif not deadline and not isinstance(self._strategy, AchievementReaction):
            self._strategy = AchievementReaction()

    def comment(self, delta: int) -> str:
        if delta >= 3:
            return "좋아, 이 속도로 가지."
        if delta > 0:
            return "음, 성실하군."
        return "자네, 지금 그럴 때인가?"


class Senior(Character):
    role = "친절한 선배"

    def __init__(self) -> None:
        super().__init__("senior", "윤 선배", 40, SocialReaction())

    def comment(self, delta: int) -> str:
        if delta >= 5:
            return "오늘 재밌었다. 힘든 거 있으면 말해."
        if delta > 0:
            return "오, 고마워. 다음엔 내가 살게."
        return "요즘 얼굴 보기 힘드네."


class Rival(Character):
    role = "경쟁 동기"

    def __init__(self) -> None:
        super().__init__("rival", "동기 태민", 30, CompetitiveReaction())

    def comment(self, delta: int) -> str:
        if delta > 0:
            return "너 생각보다 괜찮은 애네."
        return "...또 실험실에 있었어?"


class Junior(Character):
    role = "연구실 막내"

    def __init__(self) -> None:
        super().__init__("junior", "막내 하람", 40, CaringReaction())

    def comment(self, delta: int) -> str:
        if delta > 0:
            return "선배님 덕분에 살았어요!"
        return "선배님 바쁘시죠..."


def create_cast() -> list[Character]:
    return [Professor(), Senior(), Rival(), Junior()]
