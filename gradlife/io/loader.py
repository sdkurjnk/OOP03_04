"""텍스트 데이터 파일을 읽어 객체로 만든다. 형식은 data/ 폴더의 각 파일 머리말 참고.

파일이 없거나 형식이 틀리면 "파일:줄번호"가 담긴 DataError를 던진다.
"""
from __future__ import annotations

import os
from typing import Callable

from ..model.condition import DataError, parse_condition
from ..model.dialogue import AUTO, END, Choice, ChoiceNode, ConditionNode, EffectNode, LineNode, Scene
from ..model.effect import parse_effects
from ..model.ending import Ending, EndingJudge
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


def load_scenes(path: str) -> dict[str, Scene]:
    scenes: dict[str, Scene] = {}
    current: Scene | None = None
    open_choice: ChoiceNode | None = None   # '>' 줄이 붙을 선택지 노드

    def close_scene() -> None:
        nonlocal current, open_choice
        if current is None:
            return
        current.finalize()
        if current.id in scenes:
            raise DataError(f"씬 id 중복: {current.id}")
        scenes[current.id] = current
        current, open_choice = None, None

    def handle(line: str) -> None:
        nonlocal current, open_choice
        if line.startswith("@scene"):
            close_scene()
            parts = _fields(line[len("@scene"):])
            if not parts[0]:
                raise DataError("씬 id가 없습니다")
            current = Scene(parts[0], _field(parts, 1) or parts[0])
            return
        if current is None:
            raise DataError("@scene 선언 전에 노드가 나왔습니다")

        if line.startswith(">"):
            if open_choice is None:
                raise DataError("choice 노드 없이 선택지(>)가 나왔습니다")
            parts = _fields(line[1:])
            if not parts[0]:
                raise DataError("선택지 문구가 없습니다")
            open_choice.add(Choice(parts[0], parse_effects(_field(parts, 1)),
                                   _link(_field(parts, 2))))
            return

        words = line.split(None, 2)
        if len(words) < 2:
            raise DataError("노드 형식: id 종류 ...")
        node_id, kind = words[0], words[1]
        parts = _fields(words[2] if len(words) > 2 else "")
        open_choice = None

        if kind == "line":
            if len(parts) < 2 or not parts[1]:
                raise DataError("line 형식: id line 화자 | 대사 [| 다음]")
            current.add(LineNode(node_id, parts[0], parts[1].replace("\\n", "\n"),
                                 _link(_field(parts, 2))))
        elif kind == "choice":
            open_choice = ChoiceNode(node_id)
            current.add(open_choice)
        elif kind == "if":
            if len(parts) < 3:
                raise DataError("if 형식: id if 조건 | 참 | 거짓")
            current.add(ConditionNode(node_id, parse_condition(parts[0]),
                                      _link(parts[1]), _link(parts[2])))
        elif kind == "do":
            current.add(EffectNode(node_id, parse_effects(parts[0]), _link(_field(parts, 1))))
        else:
            raise DataError(f"알 수 없는 노드 종류: {kind}")

    _for_each_line(path, handle, close_scene)
    return scenes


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