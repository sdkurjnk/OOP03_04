"""[State] 화면 하나를 담당하는 게임 진행 상태들."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

from .action import WeekPlan
from .context import GameContext
from .dialogue import END, ChoiceView, LineView, Scene
from .effect import signed
from .memento import Phase
from .stats import Stats, StatType
from .ui import (HEIGHT, STAT_COLORS, WIDTH, Button, Theme, draw_avatar, draw_card, draw_chip,
                 draw_gauge, draw_text, wrap)

if TYPE_CHECKING:
    from .game import Game

ADVANCE_KEYS = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
NUMBER_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6,
               pygame.K_7, pygame.K_8, pygame.K_9]


class GameState(ABC):
    def __init__(self) -> None:
        self.buttons: list[Button] = []

    def enter(self, game: "Game") -> None:
        """이 상태로 바뀐 직후 한 번."""

    def handle_event(self, game: "Game", event: pygame.event.Event) -> None:
        for button in self.buttons:
            if button.handle(event):
                return
        if event.type == pygame.KEYDOWN:
            self.on_key(game, event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.on_click(game, event.pos)

    def on_key(self, game: "Game", key: int) -> None:
        pass

    def on_click(self, game: "Game", pos) -> None:
        pass

    def update(self, game: "Game", dt: float) -> None:
        pass

    @abstractmethod
    def draw(self, game: "Game", surface: pygame.Surface) -> None:
        ...

    def draw_buttons(self, game: "Game", surface: pygame.Surface) -> None:
        for button in self.buttons:
            button.draw(surface, game.fonts)


def color_for_delta(delta: int):
    return Theme.PLUS if delta > 0 else Theme.MINUS


# ── 타이틀 ───────────────────────────────────────────────────────


class TitleState(GameState):
    def enter(self, game):
        x, width = WIDTH // 2 - 160, 320
        self.buttons = [
            Button((x, 360, width, 56), "새 게임", lambda: self._new(game), style="primary"),
            Button((x, 428, width, 52), "이어하기", lambda: self._load(game)),
            Button((x, 492, width, 52), "종료", game.quit),
        ]

    def _new(self, game):
        game.new_game()
        game.change_state(WeekPlanningState())

    def _load(self, game):
        if not game.load_from_file():
            game.toast("불러올 저장 파일이 없거나 손상됐습니다")

    def on_key(self, game, key):
        if key in (pygame.K_1, pygame.K_n) or key in ADVANCE_KEYS:
            self._new(game)
        elif key in (pygame.K_2, pygame.K_l):
            self._load(game)
        elif key in (pygame.K_3, pygame.K_q, pygame.K_ESCAPE):
            game.quit()

    def draw(self, game, surface):
        fonts = game.fonts
        surface.fill(Theme.BG)
        draw_card(surface, (WIDTH // 2 - 280, 70, 560, 540), radius=28)
        draw_chip(surface, fonts.get(14, bold=True), "석사 1학기 · 16주", (WIDTH // 2 - 60, 120))
        draw_text(surface, fonts.get(52, bold=True), "대학원 생존기", Theme.TEXT,
                  (WIDTH // 2, 162), align="center")
        draw_text(surface, fonts.get(22), "1학기를 버텨라", Theme.SUB, (WIDTH // 2, 236),
                  align="center")
        draw_text(surface, fonts.get(16),
                  "매주 할 일 두 가지를 고르고,\n16주 뒤의 나를 확인하세요.", Theme.SUB,
                  (WIDTH // 2, 286), align="center")
        self.draw_buttons(game, surface)
        draw_text(surface, fonts.get(13), "1 새 게임 · 2 이어하기 · 3 종료", Theme.FAINT,
                  (WIDTH // 2, 566), align="center")


# ── 일정 짜기 ────────────────────────────────────────────────────


class WeekPlanningState(GameState):
    """이번 주 일정을 짠다. 일정은 실행 전까지 취소할 수 있는 Command 큐다."""

    MILESTONES = {1: "첫 면담", 4: "랩미팅", 8: "중간 면담", 16: "종강"}
    SLOT_Y = 462

    def enter(self, game):
        for character in game.ctx.characters:
            character.on_week_start(game.ctx.week)
        game.checkpoint(Phase.PLANNING)
        self.plan = WeekPlan()

        self.buttons = []
        for i, action in enumerate(game.actions.actions):
            rect = (416 + (i % 2) * 280, 132 + (i // 2) * 100, 268, 90)
            self.buttons.append(Button(rect, action.name, lambda a=action: self._add(game, a),
                                       style="card", sub=action.summary, badge=str(i + 1)))
        self.buttons += [
            Button((416, 604, 96, 44), "되감기", lambda: self._rewind(game)),
            Button((520, 604, 80, 44), "저장", lambda: self._save(game)),
            Button((608, 604, 104, 44), "불러오기", lambda: self._load(game)),
        ]
        self.run_button = Button((728, 598, 232, 54), "이번 주 시작", lambda: self._run(game),
                                 style="primary")
        self.buttons.append(self.run_button)

    # 입력 처리

    def _add(self, game, action):
        if not self.plan.add(action):
            game.toast("일정이 가득 찼습니다. 시작하거나 일정을 눌러 취소하세요")

    def _undo(self, game):
        if not self.plan.undo():
            game.toast("취소할 일정이 없습니다")

    def _run(self, game):
        if not self.plan.full:
            game.toast("일정 두 칸을 모두 채워야 합니다")
        else:
            game.change_state(WeekRunState(self.plan))

    def _save(self, game):
        game.toast("저장했습니다" if game.save_to_file() else "저장에 실패했습니다")

    def _load(self, game):
        if game.load_from_file():
            game.toast("불러왔습니다")
        else:
            game.toast("불러올 저장 파일이 없거나 손상됐습니다")

    def _rewind(self, game):
        if game.rewind(1):
            game.toast("직전 선택 지점으로 되돌아갔습니다")
        else:
            game.toast("더 되돌아갈 지점이 없습니다")

    def on_key(self, game, key):
        actions = game.actions.actions
        if key in NUMBER_KEYS[:len(actions)]:
            self._add(game, actions[NUMBER_KEYS.index(key)])
        elif key in (pygame.K_u, pygame.K_BACKSPACE):
            self._undo(game)
        elif key == pygame.K_g or key in ADVANCE_KEYS:
            self._run(game)
        elif key == pygame.K_s:
            self._save(game)
        elif key == pygame.K_l:
            self._load(game)
        elif key == pygame.K_r:
            self._rewind(game)

    def _slot_rect(self, index: int) -> pygame.Rect:
        return pygame.Rect(416 + index * 280, self.SLOT_Y, 268, 56)

    def on_click(self, game, pos):
        # 마지막으로 담은 일정을 누르면 취소된다.
        last = len(self.plan.items) - 1
        if last >= 0 and self._slot_rect(last).collidepoint(pos):
            self._undo(game)

    def update(self, game, dt):
        self.run_button.enabled = self.plan.full

    # 그리기

    def draw(self, game, surface):
        ctx = game.ctx
        surface.fill(Theme.BG)
        self._draw_week_bar(game, surface)
        self._draw_stats(game, surface)
        self._draw_people(game, surface)

        fonts = game.fonts
        draw_card(surface, (400, 84, 576, 580))
        draw_text(surface, fonts.get(20, bold=True), "이번 주 할 일", Theme.TEXT, (420, 98))
        draw_text(surface, fonts.get(14), "두 가지를 골라 순서대로 실행합니다", Theme.SUB,
                  (956, 103), align="right")

        draw_text(surface, fonts.get(14, bold=True), "이번 주 일정", Theme.SUB, (420, 436))
        for i in range(WeekPlan.SLOTS):
            rect = self._slot_rect(i)
            filled = i < len(self.plan.items)
            draw_card(surface, rect, Theme.ACCENT_SOFT if filled else Theme.BG, 14,
                      Theme.ACCENT if filled else None)
            label = f"{i + 1}. {self.plan.items[i].name}" if filled else f"{i + 1}. 비어 있음"
            draw_text(surface, fonts.get(17, bold=filled), label,
                      Theme.ACCENT if filled else Theme.FAINT, (rect.x + 16, rect.y + 17))
            if filled and i == len(self.plan.items) - 1:
                draw_text(surface, fonts.get(13), "눌러서 취소", Theme.SUB,
                          (rect.right - 14, rect.y + 20), align="right")
        draw_text(surface, fonts.get(13),
                  "1~6 추가 · U 취소 · Enter 시작 · S 저장 · L 불러오기 · R 되감기", Theme.FAINT,
                  (420, 540))
        self.draw_buttons(game, surface)

    def _draw_week_bar(self, game, surface):
        fonts, week = game.fonts, game.ctx.week
        draw_text(surface, fonts.get(28, bold=True), f"{week}주차", Theme.TEXT, (28, 20))
        draw_text(surface, fonts.get(15), f"/ {GameContext.TOTAL_WEEKS}주", Theme.SUB,
                  (28 + fonts.get(28, bold=True).size(f"{week}주차")[0] + 8, 33))
        left, right, y = 250, 950, 30
        pygame.draw.line(surface, Theme.LINE, (left, y), (right, y), 4)
        step = (right - left) / (GameContext.TOTAL_WEEKS - 1)
        pygame.draw.line(surface, Theme.ACCENT, (left, y), (left + step * (week - 1), y), 4)
        for w in range(1, GameContext.TOTAL_WEEKS + 1):
            x = int(left + step * (w - 1))
            milestone = w in self.MILESTONES
            radius = 7 if milestone else 4
            if w < week:
                pygame.draw.circle(surface, Theme.ACCENT, (x, y), radius)
            elif w == week:
                pygame.draw.circle(surface, Theme.ACCENT, (x, y), radius + 3)
                pygame.draw.circle(surface, Theme.CARD, (x, y), radius - 1)
            else:
                pygame.draw.circle(surface, Theme.CARD, (x, y), radius)
                pygame.draw.circle(surface, Theme.FAINT, (x, y), radius, 2)
            if milestone:
                draw_text(surface, fonts.get(12), self.MILESTONES[w],
                          Theme.TEXT if w == week else Theme.SUB, (x, y + 14), align="center")

    def _draw_stats(self, game, surface):
        fonts = game.fonts
        draw_card(surface, (24, 84, 360, 248))
        draw_text(surface, fonts.get(20, bold=True), "내 상태", Theme.TEXT, (44, 98))
        y = 140
        for stat in StatType:
            value = game.ctx.stats.get(stat)
            low = stat in (StatType.MENTAL, StatType.STAMINA) and value <= 25
            draw_text(surface, fonts.get(15), stat.label, Theme.SUB, (44, y))
            draw_text(surface, fonts.get(16, bold=True), str(value),
                      Theme.MINUS if low else Theme.TEXT, (364, y - 1), align="right")
            draw_gauge(surface, (44, y + 24, 320, 10), value / Stats.MAX,
                       Theme.MINUS if low else STAT_COLORS[stat.value])
            y += 47

    def _draw_people(self, game, surface):
        fonts = game.fonts
        draw_card(surface, (24, 344, 360, 320))
        draw_text(surface, fonts.get(20, bold=True), "연구실 사람들", Theme.TEXT, (44, 358))
        y = 400
        for character in game.ctx.characters:
            draw_avatar(surface, fonts, (64, y + 22), 20, character.id, character.name)
            draw_text(surface, fonts.get(16, bold=True), character.name, Theme.TEXT, (96, y))
            name_width = fonts.get(16, bold=True).size(character.name)[0]
            draw_text(surface, fonts.get(13), character.role, Theme.SUB,
                      (96 + name_width + 8, y + 3))
            alert = character.strategy.label == "마감 예민"
            chip_font = fonts.get(12, bold=True)
            chip_width = chip_font.size(character.strategy.label)[0] + 16
            draw_chip(surface, chip_font, character.strategy.label, (364 - chip_width, y - 2),
                      Theme.MINUS if alert else Theme.SUB,
                      (255, 235, 238) if alert else Theme.BG)
            draw_gauge(surface, (96, y + 30, 228, 8),
                       character.affection / character.MAX_AFFECTION, (240, 98, 146))
            draw_text(surface, fonts.get(14, bold=True), str(character.affection), Theme.TEXT,
                      (364, y + 23), align="right")
            y += 64


# ── 일정 실행 ────────────────────────────────────────────────────


@dataclass
class _RunEntry:
    name: str
    stat_rows: list[tuple[str, int, int]]            # (이름, 이전 값, 이후 값)
    notes: list[str]
    reactions: list[tuple[str, str, int, str]] = field(default_factory=list)  # id, 이름, 변화, 한마디


class WeekRunState(GameState):
    """짠 일정을 순서대로 실행하고 결과를 보여 준다."""

    def __init__(self, plan: WeekPlan) -> None:
        super().__init__()
        self._plan = plan
        self.entries: list[_RunEntry] = []

    def enter(self, game):
        ctx = game.ctx
        for action in self._plan.items:
            before = ctx.stats.snapshot()
            result = action.execute(ctx)
            after = ctx.stats.snapshot()
            rows = [(stat.label, before[stat], after[stat]) for stat in StatType
                    if result.delta[stat] != 0]
            entry = _RunEntry(result.action_name, rows, result.notes)
            # 같은 행동 결과에 인물마다 다르게 반응한다(다형성 + 전략).
            for character in ctx.characters:
                delta = character.react(result, ctx)
                if delta != 0:
                    entry.reactions.append(
                        (character.id, character.name, delta, character.comment(delta)))
            self.entries.append(entry)
        self.buttons = [Button((WIDTH // 2 - 130, 606, 260, 54), "계속",
                               lambda: game.advance(), style="primary")]

    def on_key(self, game, key):
        if key in ADVANCE_KEYS:
            game.advance()

    def draw(self, game, surface):
        fonts = game.fonts
        surface.fill(Theme.BG)
        draw_text(surface, fonts.get(28, bold=True), f"{game.ctx.week}주차 진행", Theme.TEXT,
                  (28, 20))
        draw_text(surface, fonts.get(15), "이번 주에 일어난 일", Theme.SUB, (28, 58))
        for i, entry in enumerate(self.entries):
            self._draw_entry(game, surface, entry, pygame.Rect(24 + i * 484, 92, 468, 498), i)
        self.draw_buttons(game, surface)

    def _draw_entry(self, game, surface, entry, rect, index):
        fonts = game.fonts
        draw_card(surface, rect)
        x, y, right = rect.x + 24, rect.y + 20, rect.right - 24
        draw_chip(surface, fonts.get(13, bold=True), f"{index + 1}번째", (x, y))
        draw_text(surface, fonts.get(24, bold=True), entry.name, Theme.TEXT, (x, y + 34))
        y += 82

        if not entry.stat_rows:
            draw_text(surface, fonts.get(15), "스탯 변화 없음", Theme.SUB, (x, y))
            y += 30
        for label, before, after in entry.stat_rows:
            delta = after - before
            draw_text(surface, fonts.get(16), label, Theme.SUB, (x, y))
            draw_text(surface, fonts.get(16), f"{before} → {after}", Theme.TEXT, (right - 56, y),
                      align="right")
            draw_text(surface, fonts.get(16, bold=True), signed(delta), color_for_delta(delta),
                      (right, y), align="right")
            y += 30
        for note in entry.notes:
            y = draw_text(surface, fonts.get(14), note, Theme.SUB, (x, y + 4), rect.width - 48) + 4

        y += 12
        pygame.draw.line(surface, Theme.LINE, (x, y), (right, y))
        y += 14
        draw_text(surface, fonts.get(14, bold=True), "연구실 반응", Theme.SUB, (x, y))
        y += 30
        if not entry.reactions:
            draw_text(surface, fonts.get(15), "아무도 신경 쓰지 않았다.", Theme.FAINT, (x, y))
        for char_id, name, delta, comment in entry.reactions:
            draw_avatar(surface, fonts, (x + 16, y + 20), 16, char_id, name)
            draw_text(surface, fonts.get(15, bold=True), name, Theme.TEXT, (x + 42, y))
            draw_text(surface, fonts.get(15, bold=True), f"호감도 {signed(delta)}",
                      color_for_delta(delta), (right, y), align="right")
            draw_text(surface, fonts.get(14), f"\"{comment}\"", Theme.SUB, (x + 42, y + 22),
                      rect.width - 90)
            y += 54


# ── 이벤트 씬 ────────────────────────────────────────────────────


class SceneState(GameState):
    """대화 그래프를 노드 하나씩 진행한다. 노드가 알려 주는 것만 보여 주고 입력을 넘겨준다."""

    CHARS_PER_SECOND = 55

    def __init__(self, scene: Scene, node_id: str) -> None:
        super().__init__()
        self._scene = scene
        self._node_id = node_id
        self._checkpointed = ""          # 이미 체크포인트를 남긴 노드
        self._view: LineView | ChoiceView | None = None
        self._line = LineView("", "", "")   # 대화 상자에 떠 있는 마지막 대사
        self._is_notice = False          # 지금 줄이 효과 요약인가
        self._shown = 0.0                # 타자기 효과: 지금까지 드러난 글자 수
        self._finished = False

    def enter(self, game):
        self._present(game)

    def _present(self, game) -> None:
        """화면에 보여 줄 노드가 나올 때까지 조용한 노드(분기, 효과)를 처리한다."""
        self.buttons = []
        while True:
            if self._node_id == END:
                self._finished = True
                game.advance()
                return
            node = self._scene.node(self._node_id)
            view = node.present(game.ctx)
            if view is None:
                result = node.resolve(game.ctx, None)
                self._node_id = result.next
                if result.summary:
                    self._show_notice(result.summary)
                    return
                continue
            if node.is_checkpoint and self._checkpointed != node.id:
                game.checkpoint(Phase.SCENE, self._scene.id, node.id)
                self._checkpointed = node.id
            self._view = view
            self._is_notice = False
            if isinstance(view, LineView):
                self._line, self._shown = view, 0.0
            else:
                self._build_choice_buttons(game, view)
            return

    def _show_notice(self, summary: str) -> None:
        self._view = self._line = LineView("", "", "→ " + summary)
        self._is_notice, self._shown = True, 0.0

    def _build_choice_buttons(self, game, view: ChoiceView) -> None:
        height, gap = 78, 14
        top = 96 + (318 - (len(view.options) * (height + gap) - gap)) // 2
        for i, option in enumerate(view.options):
            # "문구 (대가)" 형태면 괄호 안을 설명으로 나눠 보여 준다.
            label, sub = option, ""
            if option.endswith(")") and " (" in option:
                label, sub = option[:-1].rsplit(" (", 1)
            rect = (120, top + i * (height + gap), 760, height)
            self.buttons.append(Button(rect, label, lambda index=i: self._choose(game, index),
                                       style="card", sub=sub, badge=str(i + 1)))
        self.buttons.append(Button((856, 22, 116, 40), "되감기 (R)", lambda: self._rewind(game)))

    def _choose(self, game, index: int) -> None:
        node = self._scene.node(self._node_id)
        result = node.resolve(game.ctx, index)
        self._node_id = result.next
        self.buttons = []
        if result.summary:
            self._show_notice(result.summary)
        else:
            self._present(game)

    def _rewind(self, game) -> None:
        if game.rewind(1):
            game.toast("직전 선택 지점으로 되돌아갔습니다")
        else:
            game.toast("더 되돌아갈 지점이 없습니다")

    def _next_line(self, game) -> None:
        if self._finished or not isinstance(self._view, LineView):
            return
        if self._shown < len(self._line.text):
            self._shown = float(len(self._line.text))   # 첫 입력은 글자를 모두 드러낸다
            return
        if not self._is_notice:
            self._node_id = self._scene.node(self._node_id).resolve(game.ctx, None).next
        self._present(game)

    def on_key(self, game, key):
        if isinstance(self._view, ChoiceView):
            if key in NUMBER_KEYS[:len(self._view.options)]:
                self._choose(game, NUMBER_KEYS.index(key))
            elif key == pygame.K_r:
                self._rewind(game)
        elif key in ADVANCE_KEYS:
            self._next_line(game)

    def on_click(self, game, pos):
        self._next_line(game)

    def update(self, game, dt):
        self._shown = min(float(len(self._line.text)), self._shown + dt * self.CHARS_PER_SECOND)

    def draw(self, game, surface):
        fonts = game.fonts
        surface.fill(Theme.BG)
        chip = draw_chip(surface, fonts.get(14, bold=True), f"{game.ctx.week}주차 이벤트", (28, 28))
        draw_text(surface, fonts.get(26, bold=True), self._scene.title, Theme.TEXT,
                  (chip.right + 12, 22))

        stage = pygame.Rect(24, 84, 952, 342)
        draw_card(surface, stage)
        choosing = isinstance(self._view, ChoiceView)
        if choosing:
            draw_text(surface, fonts.get(15), "어떻게 할까?", Theme.SUB, (WIDTH // 2, 100),
                      align="center")
        elif self._line.speaker_id:
            self._draw_speaker(game, surface, stage)
        else:
            dots = fonts.get(40, bold=True).render("· · ·", True, Theme.LINE)
            surface.blit(dots, dots.get_rect(center=stage.center))

        box = pygame.Rect(24, 438, 952, 218)
        draw_card(surface, box)
        y = box.y + 22
        if self._line.speaker:
            draw_chip(surface, fonts.get(15, bold=True), self._line.speaker, (box.x + 28, y),
                      (255, 255, 255), self._avatar_color())
            y += 40
        text = self._line.text[:int(self._shown)]
        color = Theme.ACCENT if self._is_notice else Theme.TEXT
        draw_text(surface, fonts.get(21, bold=self._is_notice), text, color, (box.x + 30, y),
                  box.width - 60, 10)
        if not choosing and self._shown >= len(self._line.text):
            draw_text(surface, fonts.get(13), "클릭 또는 Space ▼", Theme.FAINT,
                      (box.right - 24, box.bottom - 30), align="right")
        self.draw_buttons(game, surface)

    def _avatar_color(self):
        from .ui import AVATAR_COLORS
        return AVATAR_COLORS.get(self._line.speaker_id, Theme.SUB)

    def _draw_speaker(self, game, surface, stage):
        fonts = game.fonts
        character = game.ctx.find_character(self._line.speaker_id)
        center = (stage.centerx, stage.y + 140)
        pygame.draw.circle(surface, Theme.BG, center, 92)
        draw_avatar(surface, fonts, center, 76, self._line.speaker_id, self._line.speaker)
        draw_text(surface, fonts.get(20, bold=True), self._line.speaker, Theme.TEXT,
                  (stage.centerx, stage.y + 244), align="center")
        if character:
            draw_text(surface, fonts.get(14), f"{character.role} · 호감도 {character.affection}",
                      Theme.SUB, (stage.centerx, stage.y + 274), align="center")


# ── 엔딩 ─────────────────────────────────────────────────────────


class EndingState(GameState):
    def enter(self, game):
        self._ending = game.decide_ending()
        self._text = "\n".join(line.strip() for line in self._ending.text.split("\n"))
        y = 566
        self.buttons = [
            Button((190, y, 150, 50), "되감기 (R)", lambda: self._rewind(game)),
            Button((352, y, 296, 50), "타이틀로", lambda: game.change_state(TitleState()),
                   style="primary"),
            Button((660, y, 150, 50), "종료", game.quit),
        ]

    def _rewind(self, game):
        # 엔딩 화면은 체크포인트를 남기지 않으므로 가장 최근 지점으로 바로 돌아간다.
        if game.rewind(0):
            game.toast("직전 선택 지점으로 되돌아갔습니다")
        else:
            game.toast("되돌아갈 지점이 없습니다")

    def on_key(self, game, key):
        if key == pygame.K_r:
            self._rewind(game)
        elif key in (pygame.K_t,) or key in ADVANCE_KEYS:
            game.change_state(TitleState())
        elif key in (pygame.K_q, pygame.K_ESCAPE):
            game.quit()

    def draw(self, game, surface):
        fonts, ctx = game.fonts, game.ctx
        surface.fill(Theme.BG)
        card = pygame.Rect(150, 40, 700, 600)
        draw_card(surface, card, radius=28)
        draw_chip(surface, fonts.get(14, bold=True), f"엔딩 · {ctx.week}주차", (card.x + 40, 70))
        draw_text(surface, fonts.get(40, bold=True), self._ending.title, Theme.TEXT,
                  (card.x + 40, 108))
        y = draw_text(surface, fonts.get(18), self._text, Theme.TEXT, (card.x + 40, 178),
                      card.width - 80, 10)

        y = max(y + 26, 330)
        pygame.draw.line(surface, Theme.LINE, (card.x + 40, y), (card.right - 40, y))
        y += 20
        left, mid = card.x + 40, card.centerx + 16
        draw_text(surface, fonts.get(14, bold=True), "한 학기의 결과", Theme.SUB, (left, y))
        draw_text(surface, fonts.get(14, bold=True), "연구실 사람들", Theme.SUB, (mid, y))
        y += 32
        for i, stat in enumerate(StatType):
            row = y + i * 36
            value = ctx.stats.get(stat)
            draw_text(surface, fonts.get(15), stat.label, Theme.SUB, (left, row))
            draw_text(surface, fonts.get(15, bold=True), str(value), Theme.TEXT, (mid - 40, row),
                      align="right")
            draw_gauge(surface, (left, row + 23, mid - 40 - left, 6), value / Stats.MAX,
                       STAT_COLORS[stat.value])
        for i, character in enumerate(ctx.characters):
            row = y + i * 36
            draw_avatar(surface, fonts, (mid + 12, row + 12), 12, character.id, character.name)
            draw_text(surface, fonts.get(15), character.name, Theme.SUB, (mid + 34, row))
            draw_text(surface, fonts.get(15, bold=True), str(character.affection), Theme.TEXT,
                      (card.right - 40, row), align="right")
            draw_gauge(surface, (mid + 34, row + 23, card.right - 40 - mid - 34, 6),
                       character.affection / character.MAX_AFFECTION, (240, 98, 146))
        self.draw_buttons(game, surface)
