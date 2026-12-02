"""한 학기의 진행 규칙: 일정 실행 → 쓰러짐 확인 → 이벤트 → 다음 주.

화면을 전혀 모른다. 다음에 무엇을 할지(NextStep)만 알려 주고, 화면 전환은 Game이 맡는다.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto

from .action import WeekPlan
from .context import GameContext
from .dialogue import Scene
from .ending import Ending, EndingJudge
from .event import EventManager
from .memento import GameMemento, Phase
from .stats import StatType


class NextStep(Enum):
    PLAN_WEEK = auto()     # 다음 주 일정 짜기
    PLAY_SCENE = auto()    # 이벤트 씬 보기 (next_scene()으로 꺼낸다)
    SHOW_ENDING = auto()   # 엔딩


@dataclass
class Reaction:
    """행동 결과를 본 인물 한 명의 반응."""
    character_id: str
    name: str
    delta: int     # 호감도 변화
    comment: str


@dataclass
class ActionReport:
    """행동 하나의 결과."""
    name: str
    stat_changes: list[tuple[StatType, int, int]]   # (스탯, 이전 값, 이후 값)
    notes: list[str]
    reactions: list[Reaction] = field(default_factory=list)


@dataclass
class WeekReport:
    """한 주 일정을 실행한 결과. 화면은 이것만 보고 그린다."""
    entries: list[ActionReport] = field(default_factory=list)


class TurnManager:
    """게임 상태(GameContext)와 이벤트·엔딩·씬을 묶어 한 학기를 진행한다."""

    def __init__(self, scenes: dict[str, Scene], events: EventManager,
                 endings: EndingJudge) -> None:
        self.scenes = scenes
        self.events = events
        self.endings = endings
        self._pending_scenes: deque[str] = deque()
        self.ctx = GameContext()
        self.reset()

    def reset(self) -> None:
        """새 게임을 시작한다."""
        self.ctx = GameContext()
        self.ctx.add_observer(self.events)
        self.events.reset()
        self._pending_scenes.clear()

    def run_week(self, plan: WeekPlan) -> WeekReport:
        """짠 일정을 순서대로 실행하고, 같은 결과에 인물마다 다르게 반응한다(다형성 + 전략)."""
        ctx = self.ctx
        report = WeekReport()
        for action in plan.items:
            before = ctx.stats.snapshot()
            result = action.execute(ctx)
            after = ctx.stats.snapshot()
            changes = [(stat, before[stat], after[stat]) for stat in StatType
                       if result.delta[stat] != 0]
            entry = ActionReport(result.action_name, changes, result.notes)
            for character in ctx.characters:
                delta = character.react(result, ctx)
                if delta != 0:
                    entry.reactions.append(Reaction(character.id, character.name, delta,
                                                    character.comment(delta)))
            report.entries.append(entry)
        return report

    def advance(self) -> NextStep:
        """행동이나 씬이 끝난 뒤: 쓰러짐 확인 → 이벤트 확인 → 씬 → 다음 주 순으로 정한다."""
        stats = self.ctx.stats
        if stats.get(StatType.MENTAL) <= 0 or stats.get(StatType.STAMINA) <= 0:
            self.ctx.set_flag("collapsed")
            self._pending_scenes.clear()
            return NextStep.SHOW_ENDING

        # 관찰자가 표시해 둔 변화를 이 시점에 한 번만 검사한다.
        self._pending_scenes.extend(self.events.collect(self.ctx))

        if self._pending_scenes:
            return NextStep.PLAY_SCENE
        if self.ctx.week >= GameContext.TOTAL_WEEKS:
            return NextStep.SHOW_ENDING
        self.ctx.set_week(self.ctx.week + 1)
        return NextStep.PLAN_WEEK

    def next_scene(self) -> Scene:
        """advance()가 PLAY_SCENE을 돌려준 뒤 볼 씬을 꺼낸다."""
        return self.scenes[self._pending_scenes.popleft()]

    def decide_ending(self) -> Ending:
        return self.endings.decide(self.ctx)

    # ── [Memento] 만들기와 복원은 TurnManager(Originator)만 한다 ──

    def create_memento(self, phase: Phase, scene_id: str = "", node_id: str = "") -> GameMemento:
        return GameMemento(
            context=self.ctx.save_state(),
            fired_events=self.events.fired,
            pending_scenes=tuple(self._pending_scenes),
            phase=phase,
            scene_id=scene_id,
            node_id=node_id,
        )

    def restore(self, memento: GameMemento) -> None:
        self.ctx.restore_state(memento.context)
        self.events.restore_fired(memento.fired_events)
        self._pending_scenes = deque(s for s in memento.pending_scenes if s in self.scenes)