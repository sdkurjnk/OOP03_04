"""대화 그래프: 노드와 씬.

pygame은 이벤트 루프로 돌기 때문에 노드가 입력을 직접 기다릴 수 없다.
그래서 노드는 "무엇을 보여 줄지"(present)와 "입력을 받은 뒤 어디로 갈지"(resolve)
두 가지만 알려 준다. 노드를 따라가는 일은 SceneRunner가, 화면과 입력은 SceneState가 맡는다.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .condition import Condition
from .errors import DataError
from .effect import Effect

if TYPE_CHECKING:
    from .context import GameContext

AUTO = "@auto"   # "파일에서 바로 다음에 오는 노드"를 뜻하는 자리표시자
END = ""         # 씬 종료


@dataclass
class LineView:
    """화면에 대사 한 줄을 보여 달라."""
    speaker_id: str   # 인물 id, "me", 지문이면 ""
    speaker: str      # 화면에 나올 이름
    text: str


@dataclass
class ChoiceOption:
    label: str
    cost: str = ""   # 고르면 치르는 대가. 없으면 ""


@dataclass
class ChoiceView:
    """선택지를 보여 달라."""
    options: list[ChoiceOption]


@dataclass
class NoticeView:
    """방금 적용된 효과의 한 줄 요약을 보여 달라."""
    text: str


@dataclass
class StepResult:
    next: str            # 다음 노드 id. END면 씬 종료
    summary: str = ""    # 방금 적용된 효과의 한 줄 요약


class DialogueNode(ABC):
    """노드끼리는 객체 참조가 아니라 id로 이어져 있어서,
    "지금 어느 노드인가"를 문자열 하나로 저장하고 복원할 수 있다."""

    is_checkpoint = False   # 되감기 지점인가

    def __init__(self, node_id: str) -> None:
        self.id = node_id

    @abstractmethod
    def present(self, ctx: "GameContext") -> LineView | ChoiceView | None:
        """보여 줄 것. None이면 화면 없이 바로 resolve한다."""

    @abstractmethod
    def resolve(self, ctx: "GameContext", choice: int | None) -> StepResult:
        """플레이어가 넘기거나(choice=None) 선택지를 고른 뒤의 결과."""

    @abstractmethod
    def links(self) -> list[str]:
        """이어질 수 있는 노드 id들."""

    @abstractmethod
    def resolve_auto(self, following: str) -> None:
        """AUTO를 실제 id로 바꾼다."""

    def validate(self, ctx: "GameContext") -> None:
        """데이터 오류(없는 인물 이름 등)가 있으면 DataError. 기본은 검사할 것이 없음."""


class LineNode(DialogueNode):
    """대사 한 줄."""

    def __init__(self, node_id: str, speaker_id: str, text: str, next_id: str) -> None:
        super().__init__(node_id)
        self._speaker_id, self._text, self._next = speaker_id, text, next_id

    def present(self, ctx):
        if self._speaker_id == "-":
            return LineView("", "", self._text)
        if self._speaker_id == "me":
            return LineView("me", "나", self._text)
        character = ctx.find_character(self._speaker_id)
        name = character.name if character else self._speaker_id
        return LineView(self._speaker_id, name, self._text)

    def validate(self, ctx):
        if self._speaker_id not in ("-", "me") and ctx.find_character(self._speaker_id) is None:
            raise DataError(f"대사에 없는 화자: {self._speaker_id}")

    def resolve(self, ctx, choice):
        return StepResult(self._next)

    def links(self):
        return [self._next]

    def resolve_auto(self, following):
        if self._next == AUTO:
            self._next = following


@dataclass
class Choice:
    """선택지 하나. 문구 끝 괄호 안은 대가로 따로 보여 준다. 예) 밤을 새운다 (몸이 축난다)"""
    text: str
    effect: Effect
    next: str

    def option(self) -> ChoiceOption:
        if self.text.endswith(")") and " (" in self.text:
            label, cost = self.text[:-1].rsplit(" (", 1)
            return ChoiceOption(label, cost)
        return ChoiceOption(self.text)

class ChoiceNode(DialogueNode):
    """선택지. 고르기 직전이 되감기 지점이 된다."""

    is_checkpoint = True

    def __init__(self, node_id: str) -> None:
        super().__init__(node_id)
        self._choices: list[Choice] = []

    def add(self, choice: Choice) -> None:
        self._choices.append(choice)

    def present(self, ctx):
        return ChoiceView([choice.option() for choice in self._choices])
    
    def resolve(self, ctx, choice):
        picked = self._choices[choice]
        picked.effect.apply(ctx)
        return StepResult(picked.next, picked.effect.describe(ctx))

    def links(self):
        return [choice.next for choice in self._choices]

    def validate(self, ctx):
        for choice in self._choices:
            choice.effect.validate(ctx)

    def resolve_auto(self, following):
        for choice in self._choices:
            if choice.next == AUTO:
                choice.next = following


class ConditionNode(DialogueNode):
    """조건에 따라 갈라지는 분기. 화면에는 아무것도 나오지 않는다."""

    def __init__(self, node_id: str, condition: Condition, if_true: str, if_false: str) -> None:
        super().__init__(node_id)
        self._condition, self._if_true, self._if_false = condition, if_true, if_false

    def present(self, ctx):
        return None

    def resolve(self, ctx, choice):
        return StepResult(self._if_true if self._condition.evaluate(ctx) else self._if_false)

    def links(self):
        return [self._if_true, self._if_false]

    def validate(self, ctx):
        self._condition.validate(ctx)

    def resolve_auto(self, following):
        if self._if_true == AUTO:
            self._if_true = following
        if self._if_false == AUTO:
            self._if_false = following


class EffectNode(DialogueNode):
    """선택 없이 바로 적용되는 효과."""

    def __init__(self, node_id: str, effect: Effect, next_id: str) -> None:
        super().__init__(node_id)
        self._effect, self._next = effect, next_id

    def present(self, ctx):
        return None

    def resolve(self, ctx, choice):
        self._effect.apply(ctx)
        return StepResult(self._next, self._effect.describe(ctx))

    def validate(self, ctx):
        self._effect.validate(ctx)

    def links(self):
        return [self._next]

    def resolve_auto(self, following):
        if self._next == AUTO:
            self._next = following


class Scene:
    """노드들을 소유하는 씬."""

    def __init__(self, scene_id: str, title: str) -> None:
        self.id = scene_id
        self.title = title
        self._nodes: dict[str, DialogueNode] = {}   # 추가한 순서가 유지된다

    @property
    def start_id(self) -> str:
        return next(iter(self._nodes))

    def add(self, node: DialogueNode) -> None:
        if node.id in self._nodes:
            raise DataError(f"노드 id 중복: {node.id}")
        self._nodes[node.id] = node

    def node(self, node_id: str) -> DialogueNode | None:
        return self._nodes.get(node_id)

    def finalize(self) -> None:
        """AUTO 연결을 채우고, 없는 노드를 가리키는 연결이 있으면 DataError."""
        if not self._nodes:
            raise DataError(f"씬 '{self.id}'에 노드가 없습니다")
        order = list(self._nodes)
        for i, node_id in enumerate(order):
            following = order[i + 1] if i + 1 < len(order) else END
            self._nodes[node_id].resolve_auto(following)
        for node in self._nodes.values():
            links = node.links()
            if not links:
                raise DataError(f"씬 '{self.id}'의 선택지 노드 '{node.id}'에 선택지가 없습니다")
            for link in links:
                if link != END and link not in self._nodes:
                    raise DataError(
                        f"씬 '{self.id}'의 노드 '{node.id}'가 없는 노드 '{link}'를 가리킵니다")

    def validate(self, ctx: "GameContext") -> None:
        """모든 노드를 검사한다. 오류에는 씬과 노드 id를 붙인다."""
        for node in self._nodes.values():
            try:
                node.validate(ctx)
            except DataError as error:
                raise DataError(f"씬 '{self.id}'의 노드 '{node.id}': {error}") from None


class SceneRunner:
    """씬 하나를 따라간다. 화면은 모르고, 지금 보여 줄 것(view)만 알려 준다.

    조용한 노드(분기, 효과)는 알아서 처리하고 대사·선택지·효과 요약에서 멈춘다.
    씬이 끝나면 view가 None이 된다.
    """

    def __init__(self, scene: Scene, ctx: "GameContext", node_id: str) -> None:
        self.scene = scene
        self.node_id = node_id
        self._ctx = ctx
        self.view: LineView | ChoiceView | NoticeView | None = None
        self._settle()

    @property
    def finished(self) -> bool:
        return self.view is None

    @property
    def at_checkpoint(self) -> bool:
        """되감기 지점(선택지)에서 멈춰 있는가."""
        if self.view is None or isinstance(self.view, NoticeView):
            return False
        return self.scene.node(self.node_id).is_checkpoint

    def next(self) -> None:
        """대사나 효과 요약을 넘긴다."""
        if isinstance(self.view, LineView):
            self.node_id = self.scene.node(self.node_id).resolve(self._ctx, None).next
        elif not isinstance(self.view, NoticeView):
            return
        self._settle()

    def choose(self, index: int) -> None:
        """선택지를 고른다."""
        result = self.scene.node(self.node_id).resolve(self._ctx, index)
        self.node_id = result.next
        if result.summary:
            self.view = NoticeView(result.summary)
        else:
            self._settle()

    def _settle(self) -> None:
        """보여 줄 것이 나올 때까지 조용한 노드를 처리한다."""
        while self.node_id != END:
            node = self.scene.node(self.node_id)
            view = node.present(self._ctx)
            if view is not None:
                self.view = view
                return
            result = node.resolve(self._ctx, None)
            self.node_id = result.next
            if result.summary:
                self.view = NoticeView(result.summary)
                return
        self.view = None