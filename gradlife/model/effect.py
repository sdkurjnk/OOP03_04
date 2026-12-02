"""선택지나 대화 노드가 게임 세계에 주는 변화."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .condition import DataError
from .stats import StatType, parse_stat

if TYPE_CHECKING:
    from .context import GameContext


def signed(value: int) -> str:
    return f"+{value}" if value > 0 else str(value)


class Effect(ABC):
    @abstractmethod
    def apply(self, ctx: "GameContext") -> None:
        ...

    @abstractmethod
    def describe(self, ctx: "GameContext") -> str:
        """플레이어에게 보여 줄 한 줄 요약. 숨은 효과(플래그)는 빈 문자열."""

    def validate(self, ctx: "GameContext") -> None:
        """데이터 오류(없는 인물 이름 등)가 있으면 DataError. 기본은 검사할 것이 없음."""


class StatEffect(Effect):
    def __init__(self, stat: StatType, amount: int) -> None:
        self._stat, self._amount = stat, amount

    def apply(self, ctx):
        ctx.stats.change(self._stat, self._amount)

    def describe(self, ctx):
        return f"{self._stat.label} {signed(self._amount)}"


class AffectionEffect(Effect):
    def __init__(self, char_id: str, amount: int) -> None:
        self._char_id, self._amount = char_id, amount

    def apply(self, ctx):
        character = ctx.find_character(self._char_id)
        if character is None:
            raise DataError(f"효과에 없는 이름: {self._char_id}")
        character.change_affection(self._amount)

    def describe(self, ctx):
        character = ctx.find_character(self._char_id)
        name = character.name if character else self._char_id
        return f"{name} 호감도 {signed(self._amount)}"

    def validate(self, ctx):
        if ctx.find_character(self._char_id) is None:
            raise DataError(f"효과에 없는 이름: {self._char_id}")


class FlagEffect(Effect):
    def __init__(self, flag: str, value: bool) -> None:
        self._flag, self._value = flag, value

    def apply(self, ctx):
        if self._value:
            ctx.set_flag(self._flag)
        else:
            ctx.clear_flag(self._flag)

    def describe(self, ctx):
        return ""


class EffectList(Effect):
    """[Composite] 여러 효과를 하나처럼 다룬다."""

    def __init__(self, effects: list[Effect] | None = None) -> None:
        self._effects = effects or []

    def apply(self, ctx):
        for effect in self._effects:
            effect.apply(ctx)

    def describe(self, ctx):
        parts = [effect.describe(ctx) for effect in self._effects]
        return " · ".join(part for part in parts if part)

    def validate(self, ctx):
        for effect in self._effects:
            effect.validate(ctx)


def parse_effects(text: str) -> EffectList:
    """"mental +10, professor -5, flag collab" 같은 문자열을 효과 목록으로 바꾼다.

    빈 문자열이나 "-"는 효과 없음. 형식이 틀리면 DataError.
    """
    text = text.strip()
    if not text or text == "-":
        return EffectList()

    effects: list[Effect] = []
    for item in text.split(","):
        words = item.split()
        if len(words) != 2:
            raise DataError(f'효과 오류: "{item.strip()}"')
        target, arg = words
        if target == "flag":
            effects.append(FlagEffect(arg, True))
        elif target == "unflag":
            effects.append(FlagEffect(arg, False))
        else:
            try:
                amount = int(arg)
            except ValueError:
                raise DataError(f'효과의 숫자 오류: "{item.strip()}"') from None
            stat = parse_stat(target)
            effects.append(StatEffect(stat, amount) if stat else AffectionEffect(target, amount))
    return EffectList(effects)
