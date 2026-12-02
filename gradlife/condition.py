"""이벤트 발생, 대화 분기, 엔딩 판정이 공통으로 쓰는 조건식."""
from __future__ import annotations

import operator
import re
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Callable

from .stats import StatType, parse_stat

if TYPE_CHECKING:
    from .context import GameContext


class DataError(Exception):
    """데이터 파일의 내용이 잘못됐을 때."""


class Condition(ABC):
    @abstractmethod
    def evaluate(self, ctx: "GameContext") -> bool:
        ...

    def validate(self, ctx: "GameContext") -> None:
        """데이터 오류(없는 인물 이름 등)가 있으면 DataError. 기본은 검사할 것이 없음.

        evaluate()와 달리 and/or의 모든 자식을 끝까지 검사한다.
        """


_OPS: dict[str, Callable[[int, int], bool]] = {
    "<=": operator.le, ">=": operator.ge, "<": operator.lt,
    ">": operator.gt, "==": operator.eq, "!=": operator.ne,
}


# ── 잎(Leaf) 조건 ──


class TrueCondition(Condition):
    def evaluate(self, ctx):
        return True


class StatCondition(Condition):
    def __init__(self, stat: StatType, op: str, value: int) -> None:
        self._stat, self._op, self._value = stat, _OPS[op], value

    def evaluate(self, ctx):
        return self._op(ctx.stats.get(self._stat), self._value)


class AffectionCondition(Condition):
    def __init__(self, char_id: str, op: str, value: int) -> None:
        self._char_id, self._op, self._value = char_id, _OPS[op], value

    def evaluate(self, ctx):
        character = ctx.find_character(self._char_id)
        if character is None:
            raise DataError(f"조건식에 없는 이름: {self._char_id}")
        return self._op(character.affection, self._value)

    def validate(self, ctx):
        if ctx.find_character(self._char_id) is None:
            raise DataError(f"조건식에 없는 이름: {self._char_id}")


class WeekCondition(Condition):
    def __init__(self, op: str, value: int) -> None:
        self._op, self._value = _OPS[op], value

    def evaluate(self, ctx):
        return self._op(ctx.week, self._value)


class FlagCondition(Condition):
    def __init__(self, flag: str) -> None:
        self._flag = flag

    def evaluate(self, ctx):
        return ctx.has_flag(self._flag)


# ── [Composite] 다른 조건을 품는 조건 ──


class AndCondition(Condition):
    def __init__(self, children: list[Condition]) -> None:
        self._children = children

    def evaluate(self, ctx):
        return all(child.evaluate(ctx) for child in self._children)

    def validate(self, ctx):
        for child in self._children:
            child.validate(ctx)


class OrCondition(Condition):
    def __init__(self, children: list[Condition]) -> None:
        self._children = children

    def evaluate(self, ctx):
        return any(child.evaluate(ctx) for child in self._children)

    def validate(self, ctx):
        for child in self._children:
            child.validate(ctx)


class NotCondition(Condition):
    def __init__(self, child: Condition) -> None:
        self._child = child

    def evaluate(self, ctx):
        return not self._child.evaluate(ctx)

    def validate(self, ctx):
        self._child.validate(ctx)


# ── 파서 ──

_TOKEN = re.compile(r"\s*(<=|>=|==|!=|<|>|\(|\)|-?\d+|[A-Za-z_]\w*)")
_NAME = re.compile(r"[A-Za-z_]\w*")
_KEYWORDS = ("and", "or", "not")


class _Parser:
    """재귀 하강 파서.

    or식  := and식 ( "or" and식 )*
    and식 := 단항 ( "and" 단항 )*
    단항  := "not" 단항 | "(" or식 ")" | 원자
    원자  := "true" | "flag" 이름 | 이름 비교연산자 정수
    """

    def __init__(self, text: str) -> None:
        self._text = text
        self._tokens = self._tokenize(text)
        self._pos = 0

    def _tokenize(self, text: str) -> list[str]:
        tokens, pos = [], 0
        stripped = text.rstrip()
        while pos < len(stripped):
            match = _TOKEN.match(stripped, pos)
            if not match:
                self._fail("해석할 수 없는 문자가 있습니다")
            tokens.append(match.group(1))
            pos = match.end()
        return tokens

    def _fail(self, why: str):
        raise DataError(f'조건식 오류({why}): "{self._text}"')

    def _peek(self) -> str | None:
        return self._tokens[self._pos] if self._pos < len(self._tokens) else None

    def _next(self, what: str) -> str:
        token = self._peek()
        if token is None:
            self._fail(f"{what} 자리가 비었습니다")
        self._pos += 1
        return token

    def parse(self) -> Condition:
        result = self._or()
        if self._peek() is not None:
            self._fail("해석할 수 없는 부분이 남았습니다")
        return result

    def _or(self) -> Condition:
        children = [self._and()]
        while self._peek() == "or":
            self._pos += 1
            children.append(self._and())
        return children[0] if len(children) == 1 else OrCondition(children)

    def _and(self) -> Condition:
        children = [self._unary()]
        while self._peek() == "and":
            self._pos += 1
            children.append(self._unary())
        return children[0] if len(children) == 1 else AndCondition(children)

    def _unary(self) -> Condition:
        if self._peek() == "not":
            self._pos += 1
            return NotCondition(self._unary())
        if self._peek() == "(":
            self._pos += 1
            inner = self._or()
            if self._peek() != ")":
                self._fail("닫는 괄호가 없습니다")
            self._pos += 1
            return inner
        return self._atom()

    def _name(self, what: str) -> str:
        token = self._next(what)
        if not _NAME.fullmatch(token) or token in _KEYWORDS:
            self._fail(f"{what} 자리에 이름이 와야 합니다")
        return token

    def _atom(self) -> Condition:
        name = self._name("조건 대상")
        if name == "true":
            return TrueCondition()
        if name == "flag":
            return FlagCondition(self._name("플래그 이름"))

        op = self._next("비교 연산자")
        if op not in _OPS:
            self._fail("비교 연산자가 필요합니다")
        number = self._next("숫자")
        if not re.fullmatch(r"-?\d+", number):
            self._fail("숫자가 필요합니다")
        value = int(number)

        if name == "week":
            return WeekCondition(op, value)
        stat = parse_stat(name)
        if stat is not None:
            return StatCondition(stat, op, value)
        return AffectionCondition(name, op, value)  # 인물 id로 본다


def parse_condition(text: str) -> Condition:
    """조건식 문자열을 조건 트리로 바꾼다. 잘못된 식이면 DataError.

    예) mental <= 25
        senior >= 65 and research >= 45
        flag collapsed or mental <= 15
        week >= 10 and not (professor > 30)
    """
    return _Parser(text).parse()
