"""연구실 인물과 반응 전략(Strategy)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Iterator

from .action import ActionKind, ActionResult
from .stats import BoundedValue, ChangeObserver, Observable, StatType
if TYPE_CHECKING:
    from .context import GameContext


# ── [Strategy] 행동 결과를 보고 호감도 변화량을 정하는 규칙 ──────────


class ReactionStrategy(ABC):
    label: str = ""
    is_alert = False   # 화면에 경고색으로 보여 줄 태도인가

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
    is_alert = True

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


class Character(Observable, ChangeObserver, ABC):
    """연구실 인물.

    호감도 변화를 알리는 쪽(Observable)이면서, 주차 변화를 구독하는 쪽(ChangeObserver)이다.
    호감도 계산은 전략에 맡기고, 서브클래스는 인물 고유의 말투(comment)와
    주차에 따른 태도 변화(on_week_changed)를 담당한다.
    """

    MIN_AFFECTION = 0
    MAX_AFFECTION = 100
    role: str = ""
    color: tuple[int, int, int] = (176, 184, 193)   # 그림이 없을 때 아바타 색

    def __init__(self, char_id: str, name: str, affection: int,
                 strategy: ReactionStrategy) -> None:
        super().__init__()
        self.id = char_id
        self.name = name
        self._affection = BoundedValue(affection, self.MIN_AFFECTION, self.MAX_AFFECTION)
        self._strategy = strategy

    @property
    def affection(self) -> int:
        return self._affection.value

    @property
    def strategy(self) -> ReactionStrategy:
        return self._strategy

    def react(self, result: ActionResult, ctx: "GameContext") -> int:
        """행동 결과에 반응하고 실제 호감도 변화량을 돌려준다."""
        before = self.affection
        self.change_affection(self._strategy.calc_delta(result, ctx))
        return self.affection - before

    def change_affection(self, amount: int) -> None:
        old, new = self._affection.add(amount)
        if new != old:
            self._notify(lambda observer: observer.on_affection_changed(self, old, new))

    def restore_affection(self, value: int) -> None:
        """메멘토 복원용: 범위만 맞추고 통지하지 않는다."""
        self._affection.set(value)

    @abstractmethod
    def comment(self, delta: int) -> str:
        """호감도가 delta만큼 변했을 때 던지는 한마디."""

class Professor(Character):
    role = "지도교수"
    color = (74, 85, 162)
    DEADLINE_WEEKS = (7, 8, 15, 16)

    def __init__(self) -> None:
        super().__init__("professor", "강 교수", 30, AchievementReaction())

    def on_week_changed(self, week: int) -> None:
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
    color = (34, 170, 130)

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
    color = (235, 120, 60)

    def __init__(self) -> None:
        super().__init__("rival", "동기 태민", 30, CompetitiveReaction())

    def comment(self, delta: int) -> str:
        if delta > 0:
            return "너 생각보다 괜찮은 애네."
        return "...또 실험실에 있었어?"


class Junior(Character):
    role = "연구실 막내"
    color = (240, 170, 30)

    def __init__(self) -> None:
        super().__init__("junior", "막내 하람", 40, CaringReaction())

    def comment(self, delta: int) -> str:
        if delta > 0:
            return "선배님 덕분에 살았어요!"
        return "선배님 바쁘시죠..."


class CharacterRegistry:
    """[Factory] 연구실 인물 목록. 인물을 만들어 등록하고 id로 찾는다.

    새 인물은 Character 서브클래스를 만들고 CAST에 한 줄만 추가하면 된다.
    """

    CAST: tuple[type[Character], ...] = (Professor, Senior, Rival, Junior)

    def __init__(self) -> None:
        self._characters = {character.id: character for character in (cls() for cls in self.CAST)}

    def __iter__(self) -> Iterator[Character]:
        return iter(self._characters.values())

    def find(self, char_id: str) -> Character | None:
        return self._characters.get(char_id)
    