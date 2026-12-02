"""대학원 생존기 동작 테스트.

실행: python tests/test.py
화면 없이(SDL dummy 드라이버) 실제 게임 루프에 키 입력을 넣어 동작을 확인한다.
리팩토링 전후로 같은 결과가 나와야 한다.
"""
import os
import random
import shutil
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from gradlife.game import Game  # noqa: E402
from gradlife.io.loader import GameLoader  # noqa: E402
from gradlife.io.resources import ResourceLocator  # noqa: E402
from gradlife.io.save_file import SaveFile  # noqa: E402
from gradlife.model.action import RestAction, WeekPlan  # noqa: E402
from gradlife.model.context import GameContext  # noqa: E402
from gradlife.model.dialogue import Choice, ChoiceOption, ChoiceView, SceneRunner  # noqa: E402
from gradlife.model.errors import DataError  # noqa: E402
from gradlife.model.memento import CheckpointHistory, Phase  # noqa: E402
from gradlife.model.stats import ChangeObserver, StatType  # noqa: E402
from gradlife.model.turn import NextStep, TurnManager  # noqa: E402

MAX_FRAMES = 3000


# ── 도우미 ──────────────────────────────────────────────────────


def make_game(test: unittest.TestCase, data_dir: str | None = None) -> Game:
    """테스트용 게임을 만든다. 저장 파일은 테스트가 끝나면 지워지는 임시 폴더에 둔다."""
    tmp = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
    return Game(ROOT, data_dir or os.path.join(ROOT, "data"), os.path.join(tmp, "save.json"))


def press(game: Game, *keys: int) -> None:
    """키를 하나씩, 한 프레임에 하나씩 누른다."""
    for key in keys:
        game.frame([pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")], 0.0)


def state_name(game: Game) -> str:
    return type(game.state).__name__


def stat_values(game: Game) -> dict:
    return {stat: game.ctx.stats.get(stat) for stat in StatType}


def play_until(game: Game, done, plan_keys=(pygame.K_4, pygame.K_4)) -> None:
    """done(game)이 참이 될 때까지 정해진 방식으로 플레이한다.

    일정은 plan_keys로 채우고, 결과와 대사는 넘기고, 선택지는 항상 첫 번째를 고른다.
    """
    for _ in range(MAX_FRAMES):
        if game.state is not None and done(game):
            return
        name = state_name(game)
        if name == "TitleState":
            press(game, pygame.K_1)
        elif name == "WeekPlanningState":
            press(game, *plan_keys, pygame.K_RETURN)
        elif name == "WeekRunState":
            press(game, pygame.K_SPACE)
        elif name == "SceneState":
            press(game, pygame.K_1, pygame.K_SPACE)
        elif name == "EndingState":
            raise AssertionError("조건을 만족하기 전에 엔딩에 도달했습니다")
        else:
            game.frame([], 0.0)
    raise AssertionError(f"{MAX_FRAMES}프레임 안에 조건을 만족하지 못했습니다")


def at_planning(week: int):
    return lambda game: state_name(game) == "WeekPlanningState" and game.ctx.week == week


def at_ending(game: Game) -> bool:
    return state_name(game) == "EndingState"


# ── 테스트 ──────────────────────────────────────────────────────


class PlaythroughTest(unittest.TestCase):
    def test_rest_only_reaches_week_16_ending(self):
        """휴식만 하면 쓰러지지 않고 16주를 채운 뒤 엔딩에 도달한다."""
        game = make_game(self)
        play_until(game, at_ending)
        self.assertEqual(game.ctx.week, 16)
        self.assertFalse(game.ctx.has_flag("collapsed"))
        self.assertEqual(game.turns.decide_ending().id, "escape")

    def test_overwork_collapses_before_week_16(self):
        """연구만 계속하면 학기 중간에 쓰러져 번아웃 엔딩이 나온다."""
        game = make_game(self)
        play_until(game, at_ending, plan_keys=(pygame.K_1, pygame.K_1))
        self.assertLess(game.ctx.week, 16)
        self.assertTrue(game.ctx.has_flag("collapsed"))
        self.assertEqual(game.turns.decide_ending().id, "burnout")

    def test_random_input_does_not_crash(self):
        """무작위 키 입력과 클릭을 넣어도 예외가 나지 않는다."""
        keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6,
                pygame.K_SPACE, pygame.K_RETURN, pygame.K_g, pygame.K_u, pygame.K_s,
                pygame.K_l, pygame.K_r, pygame.K_t, pygame.K_n]
        for seed in range(2):
            game = make_game(self)
            rnd = random.Random(seed)
            for _ in range(500):
                events = [pygame.event.Event(pygame.KEYDOWN, key=rnd.choice(keys), mod=0,
                                             unicode="")]
                if rnd.random() < 0.2:
                    pos = (rnd.randrange(1000), rnd.randrange(680))
                    events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
                game.frame(events, 0.1)


class RewindAndSaveTest(unittest.TestCase):
    def test_rewind_goes_back_to_previous_checkpoints(self):
        """2주차 일정 화면에서 되감으면 1주차 선택지로, 한 번 더 되감으면 1주차 일정 화면으로 간다."""
        game = make_game(self)
        play_until(game, at_planning(1))
        initial = stat_values(game)
        play_until(game, at_planning(2))

        press(game, pygame.K_r)
        self.assertEqual(state_name(game), "SceneState")
        self.assertEqual(game.ctx.week, 1)

        press(game, pygame.K_r)
        self.assertEqual(state_name(game), "WeekPlanningState")
        self.assertEqual(game.ctx.week, 1)
        self.assertEqual(stat_values(game), initial)

    def test_save_and_load_restores_week_and_stats(self):
        """저장한 뒤 한 주를 더 진행하고 불러오면 저장한 시점으로 돌아간다."""
        game = make_game(self)
        play_until(game, at_planning(2))
        saved = stat_values(game)
        press(game, pygame.K_s)

        play_until(game, at_planning(3))
        self.assertNotEqual(game.ctx.week, 2)

        press(game, pygame.K_l)
        self.assertEqual(state_name(game), "WeekPlanningState")
        self.assertEqual(game.ctx.week, 2)
        self.assertEqual(stat_values(game), saved)


class TurnManagerTest(unittest.TestCase):
    """진행 규칙(model)은 pygame 화면 없이 직접 돌릴 수 있다."""

    def finish_week(self, turns: TurnManager) -> NextStep:
        """씬이 나오면 첫 선택지만 골라 끝까지 보고, 그다음 단계를 돌려준다."""
        step = turns.advance()
        while step is NextStep.PLAY_SCENE:
            scene = turns.next_scene()
            runner = SceneRunner(scene, turns.ctx, scene.start_id)
            while not runner.finished:
                if isinstance(runner.view, ChoiceView):
                    runner.choose(0)
                else:
                    runner.next()
            step = turns.advance()
        return step

    def test_week_runs_without_screen(self):
        """일정을 실행하면 행동마다 결과가 나오고, 다음 주로 넘어간다."""
        turns = GameLoader(os.path.join(ROOT, "data")).load()
        plan = WeekPlan()
        plan.add(RestAction())
        plan.add(RestAction())
        report = turns.run_week(plan)
        self.assertEqual(len(report.entries), 2)
        self.assertEqual(self.finish_week(turns), NextStep.PLAN_WEEK)
        self.assertEqual(turns.ctx.week, 2)

    def test_collapse_shows_ending(self):
        """멘탈이 0이 되면 바로 엔딩으로 간다."""
        turns = GameLoader(os.path.join(ROOT, "data")).load()
        turns.ctx.stats.change(StatType.MENTAL, -1000)
        self.assertEqual(turns.advance(), NextStep.SHOW_ENDING)
        self.assertEqual(turns.decide_ending().id, "burnout")


class ObserverTest(unittest.TestCase):
    def test_professor_follows_week_changes(self):
        """교수는 주차 변화를 구독해서 마감 주간에 태도를 바꾸고, 되감으면 원래대로 돌아온다."""
        ctx = GameContext()
        professor = ctx.find_character("professor")
        before = ctx.save_state()
        ctx.set_week(7)
        self.assertEqual(professor.strategy.label, "마감 예민")
        ctx.restore_state(before)
        self.assertEqual(professor.strategy.label, "평소")

    def test_values_stay_in_range(self):
        """스탯과 호감도는 범위를 넘지 않고, 실제로 바뀐 만큼만 알린다."""
        ctx = GameContext()
        changes = []

        class Recorder(ChangeObserver):
            def on_stat_changed(self, stat, old, new):
                changes.append((stat, old, new))

        ctx.add_observer(Recorder())
        ctx.stats.change(StatType.MENTAL, 1000)
        ctx.stats.change(StatType.MENTAL, 1000)
        self.assertEqual(changes, [(StatType.MENTAL, 70, 100)])
        professor = ctx.find_character("professor")
        professor.change_affection(-1000)
        self.assertEqual(professor.affection, professor.MIN_AFFECTION)


class RulesTest(unittest.TestCase):
    def test_choice_text_is_split_into_label_and_cost(self):
        """선택지 문구 끝 괄호는 대가로 나뉜다."""
        self.assertEqual(Choice("혼자 밤을 새운다 (몸이 축난다)", None, "").option(),
                         ChoiceOption("혼자 밤을 새운다", "몸이 축난다"))
        self.assertEqual(Choice("그냥 간다", None, "").option(), ChoiceOption("그냥 간다"))

    def test_registry_finds_characters_by_id(self):
        """인물 목록은 등록한 순서대로 돌고, id로 찾을 수 있다."""
        ctx = GameContext()
        self.assertEqual([c.id for c in ctx.characters], ["professor", "senior", "rival", "junior"])
        self.assertEqual(ctx.find_character("rival").name, "동기 태민")
        self.assertIsNone(ctx.find_character("nobody"))

    def test_low_and_collapsed_use_the_same_vital_stats(self):
        """멘탈과 체력만 위험 표시와 쓰러짐 판정에 쓰인다."""
        ctx = GameContext()
        stats = ctx.stats
        stats.change(StatType.PAPER, -1000)
        self.assertFalse(stats.is_low(StatType.PAPER))
        self.assertFalse(stats.collapsed)
        stats.change(StatType.STAMINA, -(stats.get(StatType.STAMINA) - stats.LOW))
        self.assertTrue(stats.is_low(StatType.STAMINA))
        self.assertFalse(stats.collapsed)
        stats.change(StatType.STAMINA, -1000)
        self.assertTrue(stats.collapsed)


class MementoTest(unittest.TestCase):
    def make_turns(self) -> TurnManager:
        return GameLoader(os.path.join(ROOT, "data")).load()

    def test_save_file_round_trip(self):
        """저장한 메멘토를 다시 읽으면 같은 내용이 나오고, 손상된 파일은 None이다."""
        turns = self.make_turns()
        turns.ctx.set_week(5)
        turns.ctx.stats.change(StatType.PAPER, 12)
        turns.ctx.set_flag("met_professor")
        memento = turns.create_memento(Phase.PLANNING)

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        save_file = SaveFile(os.path.join(tmp, "save.json"))
        self.assertTrue(save_file.save(memento))
        self.assertEqual(save_file.load(), memento)

        with open(save_file.path, "w", encoding="utf-8") as file:
            file.write("{ broken")
        self.assertIsNone(save_file.load())

    def test_history_keeps_only_recent_checkpoints(self):
        """체크포인트가 가득 차면 오래된 것부터 버린다."""
        turns = self.make_turns()
        history = CheckpointHistory()
        for week in range(1, CheckpointHistory.MAX_CHECKPOINTS + 11):
            turns.ctx.set_week(week)
            history.push(turns.create_memento(Phase.PLANNING))
        count = 0
        while history.rewind(0) is not None:
            count += 1
        self.assertEqual(count, CheckpointHistory.MAX_CHECKPOINTS)


class DataValidationTest(unittest.TestCase):
    def copy_data(self) -> str:
        """원본 데이터 폴더를 임시 폴더에 복사해 돌려준다."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        data_dir = os.path.join(tmp, "data")
        shutil.copytree(os.path.join(ROOT, "data"), data_dir)
        return data_dir

    def replace_in(self, data_dir: str, filename: str, old: str, new: str) -> None:
        """데이터 파일 한 곳을 바꿔 오타를 만든다."""
        path = os.path.join(data_dir, filename)
        with open(path, encoding="utf-8") as file:
            text = file.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8") as file:
            file.write(text.replace(old, new, 1))

    def test_event_pointing_to_unknown_scene_is_rejected(self):
        """없는 씬을 가리키는 이벤트는 게임을 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        with open(os.path.join(data_dir, "events.txt"), "a", encoding="utf-8") as file:
            file.write("\nbroken | 10 | once | week == 2 | no_such_scene\n")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_condition_typo_is_rejected(self):
        """조건식의 스탯 이름에 오타가 있으면 게임을 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        with open(os.path.join(data_dir, "events.txt"), "a", encoding="utf-8") as file:
            file.write("\nbroken | 10 | once | mentall <= 10 | first_meeting\n")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_condition_typo_after_short_circuit_is_rejected(self):
        """and 뒤에 있어 계산되지 않는 조건의 오타도 시작할 때 잡는다."""
        data_dir = self.copy_data()
        self.replace_in(data_dir, "endings.txt", "flag collab and senior >= 60",
                        "flag collab and seniorr >= 60")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_scene_effect_typo_is_rejected(self):
        """씬 선택지 효과의 인물 이름에 오타가 있으면 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        self.replace_in(data_dir, "scenes.txt", "| senior +4, research +3 |",
                        "| seniorr +4, research +3 |")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_scene_condition_typo_is_rejected(self):
        """씬 분기 조건의 인물 이름에 오타가 있으면 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        self.replace_in(data_dir, "scenes.txt", "n4 if senior >= 50", "n4 if seniorr >= 50")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_unknown_node_kind_is_rejected(self):
        """씬 파일에 없는 노드 종류를 쓰면 게임을 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        with open(os.path.join(data_dir, "scenes.txt"), "a", encoding="utf-8") as file:
            file.write("\n@scene broken | 깨진 씬\nn1 jump somewhere\n")
        with self.assertRaises(DataError):
            make_game(self, data_dir)

    def test_scene_speaker_typo_is_rejected(self):
        """대사 화자 이름에 오타가 있으면 시작할 때 DataError가 난다."""
        data_dir = self.copy_data()
        self.replace_in(data_dir, "scenes.txt", "bad5 line senior |", "bad5 line seniorr |")
        with self.assertRaises(DataError):
            make_game(self, data_dir)


class ResourceLocatorTest(unittest.TestCase):
    def test_source_run_uses_project_folder(self):
        """소스로 실행하면 자원과 저장 파일 모두 프로젝트 폴더를 쓴다."""
        locator = ResourceLocator.detect()
        self.assertEqual(os.path.normcase(locator.resource_dir), os.path.normcase(ROOT))
        self.assertTrue(os.path.isfile(os.path.join(locator.data_dir, "scenes.txt")))
        self.assertEqual(os.path.dirname(locator.save_path), locator.user_dir)

    def test_frozen_run_reads_bundle_and_saves_next_to_executable(self):
        """실행 파일로 실행하면 자원은 압축이 풀린 폴더에서 읽고, 저장 파일은 실행 파일 옆에 둔다."""
        bundle = os.path.join(tempfile.gettempdir(), "_MEI_test")
        executable = os.path.join(tempfile.gettempdir(), "GradLife", "GradLife.exe")
        with (mock.patch.object(sys, "frozen", True, create=True),
              mock.patch.object(sys, "_MEIPASS", bundle, create=True),
              mock.patch.object(sys, "executable", executable)):
            locator = ResourceLocator.detect()
        self.assertEqual(locator.data_dir, os.path.join(bundle, "data"))
        self.assertEqual(locator.save_path,
                         os.path.join(os.path.dirname(executable), "save.json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)