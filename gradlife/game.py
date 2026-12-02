"""게임 전체를 묶는 관리자. State 패턴의 컨텍스트이자 Memento 패턴의 Originator."""
from __future__ import annotations

import os
from collections import deque

import pygame

from .io.loader import load_endings, load_events, load_scenes
from .model.action import ActionCatalog
from .model.condition import DataError
from .model.context import GameContext
from .model.dialogue import Scene
from .model.ending import Ending, EndingJudge
from .model.event import EventManager
from .model.memento import GameMemento, Phase, SaveManager
from .model.stats import StatType
from .view.display import detect_scale, enable_dpi_awareness
from .view.ui import HEIGHT, WIDTH, Canvas, Fonts, Theme, draw_card, set_asset_dir


class Game:
    FPS = 60
    TOAST_SECONDS = 2.2

    def __init__(self, base_dir: str, data_dir: str, save_path: str) -> None:
        enable_dpi_awareness()   # pygame.init()보다 먼저
        pygame.init()
        pygame.display.set_caption("대학원 생존기 : 1학기를 버텨라")
        scale = detect_scale(WIDTH, HEIGHT)
        screen = pygame.display.set_mode((round(WIDTH * scale), round(HEIGHT * scale)))
        self.canvas = Canvas(screen, scale)
        self.fonts = Fonts(base_dir, scale)
        set_asset_dir(base_dir)

        self.actions = ActionCatalog()
        self._scenes: dict[str, Scene] = load_scenes(os.path.join(data_dir, "scenes.txt"))
        self._events = EventManager()
        load_events(os.path.join(data_dir, "events.txt"), self._events)
        self._endings = EndingJudge()
        load_endings(os.path.join(data_dir, "endings.txt"), self._endings)
        self._saves = SaveManager()
        self._save_path = save_path

        self.ctx = GameContext()
        self._pending_scenes: deque[str] = deque()
        self.new_game()
        self._validate_data()

        from .view.states import TitleState   # states가 game을 참조하므로 여기서 불러온다
        self.state = None
        self._next_state = TitleState()
        self.running = True
        self._toast = ""
        self._toast_left = 0.0

    # ── 준비 ──

    def _validate_data(self) -> None:
        """데이터 파일의 오타(없는 씬, 없는 인물 이름)를 게임 도중이 아니라 시작할 때 잡는다.

        각 객체가 자기 내용을 검사한다(validate). 조건을 계산해 보는 방식과 달리
        and/or 뒤쪽처럼 계산되지 않는 부분의 오타도 잡는다.
        """
        for scene in self._scenes.values():
            scene.validate(self.ctx)
        for event in self._events.events:
            if event.scene_id not in self._scenes:
                raise DataError(f"이벤트 '{event.id}'가 없는 씬 '{event.scene_id}'를 가리킵니다")
            try:
                event.validate(self.ctx)
            except DataError as error:
                raise DataError(f"이벤트 '{event.id}': {error}") from None
        if not self._endings.endings:
            raise DataError("엔딩이 하나도 없습니다")
        for ending in self._endings.endings:
            try:
                ending.condition.validate(self.ctx)
            except DataError as error:
                raise DataError(f"엔딩 '{ending.id}': {error}") from None
        self._endings.decide(self.ctx)

    def new_game(self) -> None:
        self.ctx = GameContext()
        self.ctx.add_observer(self._events)
        self._events.reset()
        self._saves.clear()
        self._pending_scenes.clear()

    # ── 메인 루프 ──

    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            dt = clock.tick(self.FPS) / 1000.0
            self.frame(pygame.event.get(), dt)
            pygame.display.flip()
        pygame.quit()

    def frame(self, events: list[pygame.event.Event], dt: float) -> None:
        """한 프레임: 입력 → 갱신 → 그리기. 테스트에서 직접 부를 수 있게 run과 분리했다."""
        self._apply_state_change()
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            self.state.handle_event(self, self.canvas.logical_event(event))
            self._apply_state_change()
        self.state.update(self, dt)
        self._apply_state_change()
        self.state.draw(self, self.canvas)
        self._draw_toast(dt)

    def change_state(self, state) -> None:
        """다음 상태를 예약한다. 지금 실행 중인 상태의 메서드가 끝난 뒤 교체된다."""
        self._next_state = state

    def _apply_state_change(self) -> None:
        while self._next_state is not None:
            self.state, self._next_state = self._next_state, None
            self.state.enter(self)

    def quit(self) -> None:
        self.running = False

    def toast(self, message: str) -> None:
        self._toast, self._toast_left = message, self.TOAST_SECONDS

    def _draw_toast(self, dt: float) -> None:
        if self._toast_left <= 0:
            return
        self._toast_left -= dt
        font = self.fonts.get(16, bold=True)
        width, height = font.size(self._toast)
        rect = pygame.Rect(0, 0, width + 36, height + 20)
        rect.center = (WIDTH // 2, HEIGHT - 44)
        draw_card(self.canvas, rect, Theme.TEXT, rect.height // 2)
        self.canvas.blit(font.render(self._toast, True, (255, 255, 255)), rect.center, "center")

    # ── 진행 ──

    def decide_ending(self) -> Ending:
        return self._endings.decide(self.ctx)

    def advance(self) -> None:
        """행동이나 씬이 끝난 뒤: 쓰러짐 확인 → 이벤트 확인 → 씬 → 다음 주 순으로 진행한다."""
        from .view.states import EndingState, SceneState, WeekPlanningState

        stats = self.ctx.stats
        if stats.get(StatType.MENTAL) <= 0 or stats.get(StatType.STAMINA) <= 0:
            self.ctx.set_flag("collapsed")
            self._pending_scenes.clear()
            self.change_state(EndingState())
            return

        # 관찰자가 표시해 둔 변화를 이 시점에 한 번만 검사한다.
        self._pending_scenes.extend(self._events.collect(self.ctx))

        if self._pending_scenes:
            scene = self._scenes[self._pending_scenes.popleft()]
            self.change_state(SceneState(scene, scene.start_id))
        elif self.ctx.week >= GameContext.TOTAL_WEEKS:
            self.change_state(EndingState())
        else:
            self.ctx.set_week(self.ctx.week + 1)
            self.change_state(WeekPlanningState())

    # ── Memento: 만들기와 복원은 Game만 한다 ──

    def _create_memento(self, phase: Phase, scene_id: str = "", node_id: str = "") -> GameMemento:
        return GameMemento(
            week=self.ctx.week,
            stats=self.ctx.stats.snapshot(),
            affection={c.id: c.affection for c in self.ctx.characters},
            flags=self.ctx.flags,
            fired_events=self._events.fired,
            phase=phase,
            scene_id=scene_id,
            node_id=node_id,
            pending_scenes=tuple(self._pending_scenes),
        )

    def _restore(self, memento: GameMemento) -> None:
        from .view.states import SceneState, WeekPlanningState

        self.ctx.restore(memento.week, memento.flags)
        self.ctx.stats.restore(memento.stats)
        for character in self.ctx.characters:
            if character.id in memento.affection:
                value = memento.affection[character.id]
                character.restore_affection(
                    max(character.MIN_AFFECTION, min(character.MAX_AFFECTION, value)))
            character.on_week_start(memento.week)   # 주차에 따른 태도(전략)도 다시 맞춘다
        self._events.restore_fired(memento.fired_events)
        self._pending_scenes = deque(s for s in memento.pending_scenes if s in self._scenes)

        scene = self._scenes.get(memento.scene_id)
        if memento.phase is Phase.SCENE and scene and scene.node(memento.node_id):
            self.change_state(SceneState(scene, memento.node_id))
        else:
            self.change_state(WeekPlanningState())

    def checkpoint(self, phase: Phase, scene_id: str = "", node_id: str = "") -> None:
        """되감기 지점을 남긴다."""
        self._saves.push_checkpoint(self._create_memento(phase, scene_id, node_id))

    def rewind(self, skip_current: int) -> bool:
        """직전 선택 지점으로 돌아간다.

        skip_current: 지금 화면이 남긴 체크포인트를 건너뛰고 그 이전으로 갈 때 1.
        """
        if self._saves.checkpoint_count <= skip_current:
            return False
        for _ in range(skip_current):
            self._saves.pop_checkpoint()
        # 꺼낸 지점으로 돌아가면 그 화면이 체크포인트를 다시 남긴다.
        self._restore(self._saves.pop_checkpoint())
        return True

    def save_to_file(self) -> bool:
        return self._saves.save_to_file(self._create_memento(Phase.PLANNING), self._save_path)

    def load_from_file(self) -> bool:
        memento = self._saves.load_from_file(self._save_path)
        if memento is None or not 1 <= memento.week <= GameContext.TOTAL_WEEKS:
            return False
        self.new_game()
        self._restore(memento)
        return True
