"""텍스트 데이터 파일을 읽어 객체로 만든다. 형식은 data/ 폴더의 각 파일 머리말 참고.

파일이 없거나 형식이 틀리면 "파일:줄번호"가 담긴 DataError를 던진다.
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Callable

from ..model.condition import parse_condition
from ..model.dialogue import (AUTO, END, Choice, ChoiceNode, ConditionNode, DialogueNode,
                              EffectNode, LineNode, Scene)
from ..model.effect import parse_effects
from ..model.ending import Ending, EndingJudge
from ..model.errors import DataError
from ..model.event import EventManager, GameEvent
from ..model.turn import TurnManager

def _for_each_line(path: str, handle: Callable[[str], None],
                   finish: Callable[[], None] = lambda: None) -> None:
    """빈 줄과 주석(#)을 건너뛰며 한 줄씩 넘기고, 오류에 파일 위치를 붙인다."""
    try:
        file = open(path, encoding="utf-8-sig")
    except OSError:
        raise DataError(f"데이터 파일을 열 수 없습니다: {path}") from None
    line_no = 0
    with file:
        try:
            for line_no, raw in enumerate(file, start=1):
                line = raw.strip()
                if line and not line.startswith("#"):
                    handle(line)
            finish()
        except DataError as error:
            raise DataError(f"{path}:{line_no}: {error}") from None


def _fields(text: str) -> list[str]:
    return [part.strip() for part in text.split("|")]


def _field(parts: list[str], index: int) -> str:
    return parts[index] if index < len(parts) else ""


def _link(text: str) -> str:
    """연결 칸: 비어 있으면 "바로 다음 노드", end면 씬 종료."""
    if not text:
        return AUTO
    return END if text == "end" else text


# ── 씬 파일 ─────────────────────────────────────────────────────


class NodeParser(ABC):
    """[Factory] 노드 종류 하나("id 종류 ..." 줄)를 읽어 노드 객체를 만든다.

    새 노드 종류는 NodeParser 서브클래스를 만들고 NODE_PARSERS에 등록하면 된다.
    """

    kind = ""

    @abstractmethod
    def parse(self, node_id: str, parts: list[str]) -> DialogueNode:
        """parts: 종류 뒤의 내용을 '|'로 나눈 칸들."""


class LineParser(NodeParser):
    kind = "line"

    def parse(self, node_id, parts):
        if len(parts) < 2 or not parts[1]:
            raise DataError("line 형식: id line 화자 | 대사 [| 다음]")
        return LineNode(node_id, parts[0], parts[1].replace("\\n", "\n"), _link(_field(parts, 2)))


class ChoiceParser(NodeParser):
    kind = "choice"

    def parse(self, node_id, parts):
        return ChoiceNode(node_id)   # 선택지는 아래 '>' 줄에서 하나씩 붙는다


class IfParser(NodeParser):
    kind = "if"

    def parse(self, node_id, parts):
        if len(parts) < 3:
            raise DataError("if 형식: id if 조건 | 참 | 거짓")
        return ConditionNode(node_id, parse_condition(parts[0]), _link(parts[1]), _link(parts[2]))


class DoParser(NodeParser):
    kind = "do"

    def parse(self, node_id, parts):
        return EffectNode(node_id, parse_effects(parts[0]), _link(_field(parts, 1)))


NODE_PARSERS: dict[str, NodeParser] = {
    parser.kind: parser for parser in (LineParser(), ChoiceParser(), IfParser(), DoParser())
}


class SceneBuilder:
    """씬 파일을 위에서부터 읽는 동안 씬과 노드를 모은다."""

    def __init__(self) -> None:
        self.scenes: dict[str, Scene] = {}
        self._current: Scene | None = None
        self._open_choice: ChoiceNode | None = None   # '>' 줄이 붙을 선택지 노드

    def start_scene(self, scene_id: str, title: str) -> None:
        self.finish_scene()
        if not scene_id:
            raise DataError("씬 id가 없습니다")
        self._current = Scene(scene_id, title or scene_id)

    def require_scene(self) -> Scene:
        if self._current is None:
            raise DataError("@scene 선언 전에 노드가 나왔습니다")
        return self._current

    def add_node(self, node: DialogueNode) -> None:
        self.require_scene().add(node)
        self._open_choice = node if isinstance(node, ChoiceNode) else None

    def add_choice(self, choice: Choice) -> None:
        if self._open_choice is None:
            raise DataError("choice 노드 없이 선택지(>)가 나왔습니다")
        self._open_choice.add(choice)

    def finish_scene(self) -> None:
        scene = self._current
        if scene is None:
            return
        scene.finalize()
        if scene.id in self.scenes:
            raise DataError(f"씬 id 중복: {scene.id}")
        self.scenes[scene.id] = scene
        self._current, self._open_choice = None, None


def load_scenes(path: str) -> dict[str, Scene]:
    builder = SceneBuilder()

    def handle(line: str) -> None:
        if line.startswith("@scene"):
            parts = _fields(line[len("@scene"):])
            builder.start_scene(parts[0], _field(parts, 1))
            return
        builder.require_scene()

        if line.startswith(">"):
            parts = _fields(line[1:])
            if not parts[0]:
                raise DataError("선택지 문구가 없습니다")
            builder.add_choice(Choice(parts[0], parse_effects(_field(parts, 1)),
                                      _link(_field(parts, 2))))
            return

        words = line.split(None, 2)
        if len(words) < 2:
            raise DataError("노드 형식: id 종류 ...")
        node_id, kind = words[0], words[1]
        parser = NODE_PARSERS.get(kind)
        if parser is None:
            raise DataError(f"알 수 없는 노드 종류: {kind}")
        builder.add_node(parser.parse(node_id, _fields(words[2] if len(words) > 2 else "")))

    _for_each_line(path, handle, builder.finish_scene)
    return builder.scenes


# ── 이벤트, 엔딩 파일 ────────────────────────────────────────────



def load_events(path: str, events: EventManager) -> None:
    def handle(line: str) -> None:
        parts = _fields(line)
        if len(parts) != 5:
            raise DataError("형식: id | 우선순위 | once/repeat | 조건 | 씬 id")
        try:
            priority = int(parts[1])
        except ValueError:
            raise DataError(f"우선순위는 숫자여야 합니다: {parts[1]}") from None
        if parts[2] not in ("once", "repeat"):
            raise DataError(f"once 또는 repeat이어야 합니다: {parts[2]}")
        events.add(GameEvent(parts[0], priority, parts[2] == "once",
                             parse_condition(parts[3]), parts[4]))

    _for_each_line(path, handle)


def load_endings(path: str, judge: EndingJudge) -> None:
    def handle(line: str) -> None:
        parts = _fields(line)
        if len(parts) != 4:
            raise DataError("형식: id | 조건 | 제목 | 본문")
        judge.add(Ending(parts[0], parse_condition(parts[1]), parts[2],
                         parts[3].replace("\\n", "\n")))

    _for_each_line(path, handle)


class GameLoader:
    """데이터 폴더의 세 파일을 읽고 검사해서 게임 진행 관리자(TurnManager)를 만든다."""

    def __init__(self, data_dir: str) -> None:
        self._data_dir = data_dir

    def load(self) -> TurnManager:
        scenes = load_scenes(self._path("scenes.txt"))
        events = EventManager()
        load_events(self._path("events.txt"), events)
        endings = EndingJudge()
        load_endings(self._path("endings.txt"), endings)
        turns = TurnManager(scenes, events, endings)
        self.validate(turns)
        return turns

    def _path(self, name: str) -> str:
        return os.path.join(self._data_dir, name)

    @staticmethod
    def validate(turns: TurnManager) -> None:
        """데이터 파일의 오타(없는 씬, 없는 인물 이름)를 게임 도중이 아니라 시작할 때 잡는다.

        각 객체가 자기 내용을 검사한다(validate). 조건을 계산해 보는 방식과 달리
        and/or 뒤쪽처럼 계산되지 않는 부분의 오타도 잡는다.
        """
        ctx = turns.ctx
        for scene in turns.scenes.values():
            scene.validate(ctx)
        for event in turns.events.events:
            if event.scene_id not in turns.scenes:
                raise DataError(f"이벤트 '{event.id}'가 없는 씬 '{event.scene_id}'를 가리킵니다")
            try:
                event.validate(ctx)
            except DataError as error:
                raise DataError(f"이벤트 '{event.id}': {error}") from None
        if not turns.endings.endings:
            raise DataError("엔딩이 하나도 없습니다")
        for ending in turns.endings.endings:
            try:
                ending.condition.validate(ctx)
            except DataError as error:
                raise DataError(f"엔딩 '{ending.id}': {error}") from None
        turns.decide_ending()