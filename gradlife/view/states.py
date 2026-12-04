"""[State] 화면 하나를 담당하는 게임 진행 상태들."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import pygame

from ..model.action import WeekPlan
from ..model.context import GameContext
from ..model.dialogue import ChoiceView, LineView, NoticeView, Scene, SceneRunner
from ..model.effect import signed
from ..model.memento import Phase
from ..model.stats import Stats, StatType
from ..model.turn import ActionReport, WeekReport
from .ui import (HEIGHT, STAT_COLORS, WIDTH, Button, Theme, draw_card, draw_chip, draw_gauge,
                 draw_shade, draw_text, wrap)

if TYPE_CHECKING:
    from ..game import Game

ADVANCE_KEYS = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
NUMBER_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6,
               pygame.K_7, pygame.K_8, pygame.K_9]


class GameState(ABC):
    REWIND_SKIP = 1   # 이 화면이 들어올 때 남긴 체크포인트 수. 되감을 때 이만큼 건너뛴다.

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

    # 여러 화면이 같이 쓰는 동작

    def _rewind(self, game: "Game") -> None:
        if game.rewind(self.REWIND_SKIP):
            game.toast("직전 선택 지점으로 되돌아갔습니다")
        else:
            game.toast("더 되돌아갈 지점이 없습니다")

    def _load(self, game: "Game") -> None:
        if game.load_from_file():
            game.toast("불러왔습니다")
        else:
            game.toast("불러올 저장 파일이 없거나 손상됐습니다")


def color_for_delta(delta: int):
    return Theme.PLUS if delta > 0 else Theme.MINUS


def person_color(game: "Game", char_id: str, default=Theme.FAINT):
    """아바타와 이름표 색. '나'는 강조색, 인물은 인물마다 정해진 색."""
    if char_id == "me":
        return Theme.ACCENT
    character = game.ctx.find_character(char_id)
    return character.color if character else default


# ── 타이틀 ───────────────────────────────────────────────────────


class TitleState(GameState):
    def enter(self, game):
        x, width = WIDTH // 2 - 160, 320
        self.buttons = [
            Button((x, 360, width, 56), "새 게임", lambda: self._new(game), style="primary",
                   hotkeys=(pygame.K_1, pygame.K_n, *ADVANCE_KEYS)),
            Button((x, 428, width, 52), "이어하기", lambda: self._load(game),
                   hotkeys=(pygame.K_2, pygame.K_l)),
            Button((x, 492, width, 52), "종료", game.quit,
                   hotkeys=(pygame.K_3, pygame.K_q, pygame.K_ESCAPE)),
        ]

    def _new(self, game):
        game.new_game()
        game.change_state(WeekPlanningState())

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
        game.checkpoint(Phase.PLANNING)
        self.plan = WeekPlan()

        self.buttons = []
        for i, action in enumerate(game.actions.actions):
            rect = (416 + (i % 2) * 280, 132 + (i // 2) * 100, 268, 90)
            self.buttons.append(Button(rect, action.name, lambda a=action: self._add(game, a),
                                       style="card", sub=action.summary, badge=str(i + 1),
                                       hotkeys=(NUMBER_KEYS[i],)))
        self.buttons += [
            Button((416, 604, 96, 44), "되감기", lambda: self._rewind(game), hotkeys=(pygame.K_r,)),
            Button((520, 604, 80, 44), "저장", lambda: self._save(game), hotkeys=(pygame.K_s,)),
            Button((608, 604, 104, 44), "불러오기", lambda: self._load(game),
                   hotkeys=(pygame.K_l,)),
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

    def on_key(self, game, key):
        # 버튼 단축키가 처리하지 않은 키만 온다.
        if key in (pygame.K_u, pygame.K_BACKSPACE):
            self._undo(game)
        elif key == pygame.K_g or key in ADVANCE_KEYS:
            self._run(game)   # 시작 버튼이 꺼져 있어도 왜 안 되는지 알려 준다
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
        surface.line(Theme.LINE, (left, y), (right, y), 4)
        step = (right - left) / (GameContext.TOTAL_WEEKS - 1)
        surface.line(Theme.ACCENT, (left, y), (left + step * (week - 1), y), 4)
        for w in range(1, GameContext.TOTAL_WEEKS + 1):
            x = int(left + step * (w - 1))
            milestone = w in self.MILESTONES
            radius = 7 if milestone else 4
            if w < week:
                surface.circle(Theme.ACCENT, (x, y), radius)
            elif w == week:
                surface.circle(Theme.ACCENT, (x, y), radius + 3)
                surface.circle(Theme.CARD, (x, y), radius - 1)
            else:
                surface.circle(Theme.CARD, (x, y), radius)
                surface.circle(Theme.FAINT, (x, y), radius, 2)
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
            low = game.ctx.stats.is_low(stat)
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
            game.profiles.draw(surface, fonts, (64, y + 22), 20, character.id, character.name, character.color)
            draw_text(surface, fonts.get(16, bold=True), character.name, Theme.TEXT, (96, y))
            name_width = fonts.get(16, bold=True).size(character.name)[0]
            draw_text(surface, fonts.get(13), character.role, Theme.SUB,
                      (96 + name_width + 8, y + 3))
            alert = character.strategy.is_alert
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


class WeekRunState(GameState):
    """짠 일정을 실행하고(TurnManager) 결과를 보여 준다."""

    def __init__(self, plan: WeekPlan) -> None:
        super().__init__()
        self._plan = plan
        self.report = WeekReport()

    def enter(self, game):
        self.report = game.turns.run_week(self._plan)
        self.buttons = [Button((WIDTH // 2 - 130, 606, 260, 54), "계속",
                               lambda: game.advance(), style="primary", hotkeys=ADVANCE_KEYS)]
        
    def draw(self, game, surface):
        fonts = game.fonts
        surface.fill(Theme.BG)
        draw_text(surface, fonts.get(28, bold=True), f"{game.ctx.week}주차 진행", Theme.TEXT,
                  (28, 20))
        draw_text(surface, fonts.get(15), "이번 주에 일어난 일", Theme.SUB, (28, 58))
        for i, entry in enumerate(self.report.entries):
            self._draw_entry(game, surface, entry, pygame.Rect(24 + i * 484, 92, 468, 498), i)
        self.draw_buttons(game, surface)

    def _draw_entry(self, game, surface, entry: ActionReport, rect, index):
        fonts = game.fonts
        draw_card(surface, rect)
        x, y, right = rect.x + 24, rect.y + 20, rect.right - 24
        draw_chip(surface, fonts.get(13, bold=True), f"{index + 1}번째", (x, y))
        draw_text(surface, fonts.get(24, bold=True), entry.name, Theme.TEXT, (x, y + 34))
        y += 82

        if not entry.stat_changes:
            draw_text(surface, fonts.get(15), "스탯 변화 없음", Theme.SUB, (x, y))
            y += 30
        for stat, before, after in entry.stat_changes:
            delta = after - before
            draw_text(surface, fonts.get(16), stat.label, Theme.SUB, (x, y))
            draw_text(surface, fonts.get(16), f"{before} → {after}", Theme.TEXT, (right - 56, y),
                      align="right")
            draw_text(surface, fonts.get(16, bold=True), signed(delta), color_for_delta(delta),
                      (right, y), align="right")
            y += 30
        for note in entry.notes:
            y = draw_text(surface, fonts.get(14), note, Theme.SUB, (x, y + 4), rect.width - 48) + 4

        y += 12
        surface.line(Theme.LINE, (x, y), (right, y))
        y += 14
        draw_text(surface, fonts.get(14, bold=True), "연구실 반응", Theme.SUB, (x, y))
        y += 30
        if not entry.reactions:
            draw_text(surface, fonts.get(15), "아무도 신경 쓰지 않았다.", Theme.FAINT, (x, y))
        for reaction in entry.reactions:
            game.profiles.draw(surface, fonts, (x + 16, y + 20), 16, reaction.character_id,
                                reaction.name, person_color(game, reaction.character_id))            
            draw_text(surface, fonts.get(15, bold=True), reaction.name, Theme.TEXT, (x + 42, y))
            draw_text(surface, fonts.get(15, bold=True), f"호감도 {signed(reaction.delta)}",
                      color_for_delta(reaction.delta), (right, y), align="right")
            draw_text(surface, fonts.get(14), f"\"{reaction.comment}\"", Theme.SUB,
                      (x + 42, y + 22), rect.width - 90)
            y += 54


# ── 이벤트 씬 ────────────────────────────────────────────────────


class SceneState(GameState):
    """대화를 보여 주고 입력을 넘겨준다. 노드를 따라가는 일은 SceneRunner가 한다."""

    CHARS_PER_SECOND = 55

    def __init__(self, scene: Scene, node_id: str) -> None:
        super().__init__()
        self._scene = scene
        self._start_id = node_id
        self._runner: SceneRunner | None = None
        self._checkpointed = ""          # 이미 체크포인트를 남긴 노드
        self._line = LineView("", "", "")   # 대화 상자에 떠 있는 마지막 대사
        self._is_notice = False          # 지금 줄이 효과 요약인가
        self._shown = 0.0                # 타자기 효과: 지금까지 드러난 글자 수

    def enter(self, game):
        self._runner = SceneRunner(self._scene, game.ctx, self._start_id)
        self._present(game)

    def _present(self, game) -> None:
        """러너가 멈춘 곳을 화면에 옮긴다."""
        runner = self._runner
        self.buttons = []
        if runner.finished:
            game.advance()
            return
        if runner.at_checkpoint and self._checkpointed != runner.node_id:
            game.checkpoint(Phase.SCENE, self._scene.id, runner.node_id)
            self._checkpointed = runner.node_id
        view = runner.view
        if isinstance(view, ChoiceView):
            self._build_choice_buttons(game, view)
            return
        self._is_notice = isinstance(view, NoticeView)
        self._line = LineView("", "", "→ " + view.text) if self._is_notice else view
        self._shown = 0.0

    def _build_choice_buttons(self, game, view: ChoiceView) -> None:
        height, gap = 78, 14
        top = 96 + (318 - (len(view.options) * (height + gap) - gap)) // 2
        for i, option in enumerate(view.options):
            rect = (120, top + i * (height + gap), 760, height)
            self.buttons.append(Button(rect, option.label, lambda index=i: self._choose(game, index),
                                       style="card", sub=option.cost, badge=str(i + 1),
                                       hotkeys=(NUMBER_KEYS[i],)))
        self.buttons.append(Button((856, 22, 116, 40), "되감기 (R)", lambda: self._rewind(game),
                                   hotkeys=(pygame.K_r,)))
        
    def _choose(self, game, index: int) -> None:
        self._runner.choose(index)
        self._present(game)

    def _next_line(self, game) -> None:
        if self._runner.finished or self._choosing:
            return
        if self._shown < len(self._line.text):
            self._shown = float(len(self._line.text))   # 첫 입력은 글자를 모두 드러낸다
            return
        self._runner.next()
        self._present(game)

    @property
    def _choosing(self) -> bool:
        return isinstance(self._runner.view, ChoiceView)

    def on_key(self, game, key):
        # 선택지 번호와 R은 버튼 단축키가 처리한다.
        if key in ADVANCE_KEYS:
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
        has_art = game.scene_art.draw(surface, stage, self._scene.id)
        if not has_art:
            draw_card(surface, stage)
        choosing = self._choosing
        if choosing:
            if has_art:
                draw_shade(surface, stage, alpha=165)   # 선택지 카드가 그림 위에서 잘 읽히도록
            draw_text(surface, fonts.get(15), "어떻게 할까?",
                      (235, 236, 240) if has_art else Theme.SUB, (WIDTH // 2, 100), align="center")
        elif self._line.speaker_id:
            if has_art:
                self._draw_speaker_badge(game, surface, stage)
            else:
                self._draw_speaker(game, surface, stage)
        elif has_art:
            pass   # 지문: 그림만 보여 준다
        else:
            dots = fonts.get(40, bold=True).render("· · ·", True, Theme.LINE)
            surface.blit(dots, stage.center, "center")
        box = pygame.Rect(24, 438, 952, 218)
        draw_card(surface, box)
        y = box.y + 22
        if self._line.speaker:
            draw_chip(surface, fonts.get(15, bold=True), self._line.speaker, (box.x + 28, y),
                      (255, 255, 255), person_color(game, self._line.speaker_id, Theme.SUB))
            y += 40
        text = self._line.text[:int(self._shown)]
        color = Theme.ACCENT if self._is_notice else Theme.TEXT
        draw_text(surface, fonts.get(21, bold=self._is_notice), text, color, (box.x + 30, y),
                  box.width - 60, 10)
        if not choosing and self._shown >= len(self._line.text):
            draw_text(surface, fonts.get(13), "클릭 또는 Space ▼", Theme.FAINT,
                      (box.right - 24, box.bottom - 30), align="right")
        self.draw_buttons(game, surface)

    def _draw_speaker_badge(self, game, surface, stage):
        """장면 그림이 있을 때: 그림을 가리지 않게 화자를 왼쪽 아래 구석에 작게 띄운다."""
        center = (stage.x + 66, stage.bottom - 64)
        surface.circle((255, 255, 255), center, 50)
        game.profiles.draw(surface, game.fonts, center, 46, self._line.speaker_id,
                            self._line.speaker, person_color(game, self._line.speaker_id))

    def _draw_speaker(self, game, surface, stage):
        fonts = game.fonts
        character = game.ctx.find_character(self._line.speaker_id)
        center = (stage.centerx, stage.y + 140)
        surface.circle(Theme.BG, center, 92)
        game.profiles.draw(surface, fonts, center, 76, self._line.speaker_id, self._line.speaker, person_color(game, self._line.speaker_id))
        draw_text(surface, fonts.get(20, bold=True), self._line.speaker, Theme.TEXT,
                  (stage.centerx, stage.y + 244), align="center")
        if character:
            draw_text(surface, fonts.get(14), f"{character.role} · 호감도 {character.affection}",
                      Theme.SUB, (stage.centerx, stage.y + 274), align="center")


# ── 엔딩 ─────────────────────────────────────────────────────────


class EndingState(GameState):
    REWIND_SKIP = 0   # 엔딩 화면은 체크포인트를 남기지 않으므로 가장 최근 지점으로 바로 돌아간다.

    def enter(self, game):
        self._ending = game.turns.decide_ending()
        self._text = "\n".join(line.strip() for line in self._ending.text.split("\n"))
        y = 566
        self.buttons = [
            Button((190, y, 150, 50), "되감기 (R)", lambda: self._rewind(game),
                   hotkeys=(pygame.K_r,)),
            Button((352, y, 296, 50), "타이틀로", lambda: game.change_state(TitleState()),
                   style="primary", hotkeys=(pygame.K_t, *ADVANCE_KEYS)),
            Button((660, y, 150, 50), "종료", game.quit, hotkeys=(pygame.K_q, pygame.K_ESCAPE)),
        ]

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
        surface.line(Theme.LINE, (card.x + 40, y), (card.right - 40, y))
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
            game.profiles.draw(surface, fonts, (mid + 12, row + 12), 12, character.id,
                                character.name, character.color)            
            draw_text(surface, fonts.get(15), character.name, Theme.SUB, (mid + 34, row))
            draw_text(surface, fonts.get(15, bold=True), str(character.affection), Theme.TEXT,
                      (card.right - 40, row), align="right")
            draw_gauge(surface, (mid + 34, row + 23, card.right - 40 - mid - 34, 6),
                       character.affection / character.MAX_AFFECTION, (240, 98, 146))
        self.draw_buttons(game, surface)
