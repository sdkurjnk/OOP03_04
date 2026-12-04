"""게임 전체를 묶는 관리자. State 패턴의 컨텍스트.

진행 규칙과 메멘토는 TurnManager(model)가 맡고, Game은 그 결과에 맞는 화면(view)으로 바꾼다.
"""
from __future__ import annotations

import pygame

from .io.loader import GameLoader
from .io.save_file import SaveFile
from .model.action import ActionCatalog
from .model.context import GameContext
from .model.memento import CheckpointHistory, GameMemento, Phase
from .model.turn import NextStep
from .view.display import detect_scale, enable_dpi_awareness
from .view.states import EndingState, SceneState, TitleState, WeekPlanningState
from .view.ui import HEIGHT, WIDTH, Canvas, Fonts, Profiles, SceneArt, Theme, draw_card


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
        self.profiles = Profiles(base_dir)
        self.scene_art = SceneArt(base_dir)

        self.actions = ActionCatalog()
        self.turns = GameLoader(data_dir).load()
        self._history = CheckpointHistory()
        self._save_file = SaveFile(save_path)

        self.state = None
        self._next_state = TitleState()
        self.running = True
        self._toast = ""
        self._toast_left = 0.0

    @property
    def ctx(self) -> GameContext:
        return self.turns.ctx

    def new_game(self) -> None:
        self.turns.reset()
        self._history.clear()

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

    def advance(self) -> None:
        """행동이나 씬이 끝난 뒤, 진행 규칙(TurnManager)이 정한 다음 화면으로 바꾼다."""
        step = self.turns.advance()
        if step is NextStep.PLAY_SCENE:
            scene = self.turns.next_scene()
            self.change_state(SceneState(scene, scene.start_id))
        elif step is NextStep.SHOW_ENDING:
            self.change_state(EndingState())
        else:
            self.change_state(WeekPlanningState())

    # ── 되감기와 저장 ──

    def checkpoint(self, phase: Phase, scene_id: str = "", node_id: str = "") -> None:
        """되감기 지점을 남긴다."""
        self._history.push(self.turns.create_memento(phase, scene_id, node_id))

    def rewind(self, skip_current: int) -> bool:
        """직전 선택 지점으로 돌아간다.

        skip_current: 지금 화면이 남긴 체크포인트를 건너뛰고 그 이전으로 갈 때 1.
        """
        memento = self._history.rewind(skip_current)
        if memento is None:
            return False
        # 꺼낸 지점으로 돌아가면 그 화면이 체크포인트를 다시 남긴다.
        self._resume(memento)
        return True

    def save_to_file(self) -> bool:
        return self._save_file.save(self.turns.create_memento(Phase.PLANNING))

    def load_from_file(self) -> bool:
        memento = self._save_file.load()
        if memento is None:
            return False
        self.new_game()
        self._resume(memento)
        return True

    def _resume(self, memento: GameMemento) -> None:
        """메멘토 시점으로 되돌리고, 그때 보던 화면으로 바꾼다."""
        self.turns.restore(memento)
        scene = self.turns.scenes.get(memento.scene_id)
        if memento.phase is Phase.SCENE and scene and scene.node(memento.node_id):
            self.change_state(SceneState(scene, memento.node_id))
        else:
            self.change_state(WeekPlanningState())
