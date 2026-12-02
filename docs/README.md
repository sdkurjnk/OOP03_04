# 대학원 생존기 : 1학기를 버텨라

매주 할 일 두 가지를 골라 16주를 버티는 pygame 게임입니다. 행동에 따라 스탯과 인물별 호감도가 변하고, 조건이 맞으면 이벤트 씬이 열리며, 학기 말 상태에 따라 엔딩 5개 중 하나가 나옵니다.

## 실행

Python 3.10 이상과 pygame이 필요합니다.

```bash
pip install -r requirements.txt
```

```bash
python main.py
```

한글 글꼴은 운영체제에 설치된 것(macOS: Apple SD 산돌고딕 Neo, Windows: 맑은 고딕, Linux: 나눔고딕)을 자동으로 찾고, 굵은 글씨는 같은 글꼴의 Bold 파일을 씁니다. 다른 글꼴을 쓰려면 `assets/font.ttf`(굵은 글꼴은 `assets/font-bold.ttf`)로 넣어 두세요.

화면 배율(125%, 150%, 200% 등)에 맞춰 창을 크게 그려 고해상도 화면에서도 글자가 선명합니다. 창 크기를 직접 정하려면 환경 변수 `GRADLIFE_SCALE`을 지정하세요(예: PowerShell에서 `$env:GRADLIFE_SCALE="1.5"`).

인물 그림은 `assets/portraits/인물id.png`로 넣으면 코드 수정 없이 적용됩니다(`professor`, `senior`, `rival`, `junior`). 없는 인물은 색 원 아바타로 표시됩니다. 자세한 규칙은 `assets/portraits/README.txt`에 있습니다.

| 옵션 | 뜻 |
|---|---|
| `--data 폴더` | 데이터 폴더 지정 (기본 `data`) |
| `--save 파일` | 저장 파일 지정 (기본 `save.json`) |

## 실행 파일 만들기

PyInstaller로 실행 파일 하나를 만들 수 있습니다. `data/`와 `assets/`가 실행 파일 안에 함께 들어갑니다.

```bash
pip install pyinstaller
python -m PyInstaller GradLife.spec
```

결과물은 `dist/GradLife.exe`입니다. 어느 폴더로 옮겨도 실행되며, 저장 파일(`save.json`)은 실행 파일과 같은 폴더에 생깁니다. 처음 실행할 때는 압축을 푸느라 몇 초 걸릴 수 있습니다.

## 조작

마우스만으로 전부 할 수 있고, 키보드 단축키도 있습니다.

| 화면 | 마우스 | 키보드 |
|---|---|---|
| 일정 | 행동 카드를 눌러 추가, 마지막 일정을 눌러 취소 | `1`~`6` 추가, `U` 취소, `Enter` 시작 |
| 일정 | 되감기 / 저장 / 불러오기 버튼 | `R` / `S` / `L` |
| 진행 결과 | 계속 버튼 | `Space` |
| 이벤트 | 화면 클릭으로 대사 넘기기, 선택지 클릭 | `Space`, 숫자, `R` 되감기 |
| 엔딩 | 되감기 / 타이틀로 / 종료 | `R` / `Enter` / `Q` |

되감기는 직전 선택 지점(일정 화면 또는 선택지)으로 돌아갑니다. 여러 번 누르면 계속 거슬러 올라갑니다.

## 한 주의 흐름

```mermaid
flowchart LR
    A[일정 짜기] --> B[행동 실행<br/>스탯 변화 + 인물 반응]
    B --> C{쓰러졌나?}
    C -- 예 --> E[엔딩]
    C -- 아니오 --> D{발생한 이벤트?}
    D -- 있음 --> S[이벤트 씬] --> D
    D -- 없음 --> W{16주차?}
    W -- 아니오 --> A
    W -- 예 --> E
```

## 적용한 패턴

| 패턴 | 클래스 | 쓰인 곳 |
|---|---|---|
| State | `GameState` ← `TitleState`, `WeekPlanningState`, `WeekRunState`, `SceneState`, `EndingState` | 화면 전환과 입력 처리. `Game`이 컨텍스트 |
| Command | `Action` ← 6개 행동, `WeekPlan` | 행동을 일정 큐에 담았다가 실행, 실행 전 취소 가능 |
| Strategy | `ReactionStrategy` ← 5개 전략 | 같은 행동에 인물마다 다른 호감도 변화. 교수는 마감 주간(7, 8, 15, 16주)에 전략이 교체됨 |
| Observer | `ChangeObserver` ← `EventManager` | 스탯, 호감도, 주차, 플래그 변화를 통지받아 이벤트 검사 시점을 앎 |
| Composite | `Condition` ← `AndCondition`, `OrCondition`, `NotCondition` / `Effect` ← `EffectList` | 조건식과 효과 묶음을 하나처럼 다룸 |
| Memento | `GameMemento`, `Game`(Originator), `SaveManager`(Caretaker) | 되감기 체크포인트와 파일 저장 |
| Template Method | `Action.execute()` → `_perform()` | 실행 전후 스탯 차이를 공통으로 계산 |

## 처음 설계에서 바꾼 점

| 처음 설계의 문제 | 바꾼 내용 |
|---|---|
| Observer가 `Stats`에만 붙어 호감도 이벤트를 감지할 수 없음 | `ChangeObserver`가 스탯, 호감도, 주차, 플래그 변화를 모두 받음 |
| `isTriggered(Player)`로는 호감도와 주차를 볼 수 없음 | 플레이어, 인물, 주차, 플래그를 묶은 `GameContext`를 넘김 |
| 스탯이 바뀔 때마다 이벤트가 검사되어 중복 발생 | 관찰자는 "변화 있음"만 표시하고, `Game.advance()`가 이벤트 확인 단계에서 한 번만 `collect()` |
| `Action`과 `Character.react()`를 잇는 주체가 없음 | `WeekRunState`가 행동을 실행하고 `ActionResult`를 모든 인물에게 전달 |
| 인물 서브클래스와 전략의 역할이 겹침 | 전략은 호감도 계산, 서브클래스는 말투와 주차별 전략 교체를 담당 |
| 대화 노드를 Composite라고 부름 | 대화는 id로 연결된 그래프로 두고, Composite는 `Condition`과 `Effect`에 적용 |
| `Action`에 큐나 취소가 없어 Command라 하기 어려움 | `WeekPlan` 큐에 담고 실행 전 취소 |
| 메멘토에 대화 위치와 발생한 이벤트가 없음 | 씬 id, 노드 id, 대기 중인 씬, 발생한 이벤트, 플래그를 저장. 스탯은 관찰자 목록을 뺀 값만 저장 |
| `SaveManager`가 메멘토를 직접 생성 | `Game`이 만들고 복원, `SaveManager`는 보관만 함 |
| `Condition`, `Effect` 정의 없음 | 클래스 계층과 문자열 파서를 구현 |
| 엔딩을 고르는 주체가 없음 | `EndingJudge`가 `data/endings.txt` 순서대로 판정 |
| 노드의 `show()`가 화면을 직접 그림 | 노드는 보여 줄 내용(`present`)과 다음 노드(`resolve`)만 알려 주고, 그리기와 입력은 `SceneState`가 담당 |

마지막 항목은 pygame 때문에 필요했습니다. pygame은 매 프레임 이벤트 루프가 돌아야 해서 노드가 입력을 기다리며 멈출 수 없습니다. 그래서 게임 로직 모듈은 pygame을 불러오지 않고, 화면은 `ui.py`와 `states.py`만 다룹니다.

## 유스케이스 다이어그램

[`uml/usecase.md`](uml/usecase.md)를 참고하세요.

## 액티비티 다이어그램

[`uml/activity.md`](uml/activity.md)를 참고하세요.

## 클래스 다이어그램

```mermaid
classDiagram
    class Game {
        +ctx: GameContext
        -events: EventManager
        -endings: EndingJudge
        -saves: SaveManager
        +state: GameState
        +run()
        +frame(events, dt)
        +change_state(GameState)
        +advance()
        +checkpoint(phase, scene_id, node_id)
        +rewind(skip_current) bool
        -create_memento() GameMemento
        -restore(GameMemento)
    }
    class GameState {
        <<abstract>>
        +enter(game)
        +handle_event(game, event)
        +update(game, dt)
        +draw(game, surface)*
    }
    GameState <|-- TitleState
    GameState <|-- WeekPlanningState
    GameState <|-- WeekRunState
    GameState <|-- SceneState
    GameState <|-- EndingState
    Game *-- GameState
    Game *-- GameContext
    Game *-- EventManager
    Game *-- EndingJudge
    Game *-- SaveManager

    class GameContext {
        +player: Player
        +characters: list~Character~
        -week: int
        -flags: set~str~
        +find_character(id) Character
        +set_week(int)
        +set_flag(str)
        +add_observer(ChangeObserver)
    }
    class Stats {
        -values: dict
        +change(StatType, amount)
        +snapshot() dict
        +restore(values)
    }
    GameContext *-- Player
    Player *-- Stats
    GameContext *-- Character

    class ChangeObserver {
        <<interface>>
        +on_stat_changed()
        +on_affection_changed()
        +on_week_changed()
        +on_flag_changed()
    }
    Stats --> ChangeObserver : 통지
    Character --> ChangeObserver : 통지
    GameContext --> ChangeObserver : 통지
    ChangeObserver <|.. EventManager
    class EventManager {
        -events: list~GameEvent~
        -fired: set~str~
        -dirty: bool
        +collect(ctx) list~scene_id~
    }
    EventManager *-- GameEvent
    GameEvent *-- Condition

    class Character {
        <<abstract>>
        +name: str
        -affection: int
        -strategy: ReactionStrategy
        +react(ActionResult, ctx) int
        +comment(delta)* str
        +on_week_start(week)
    }
    Character <|-- Professor
    Character <|-- Senior
    Character <|-- Rival
    Character <|-- Junior
    class ReactionStrategy {
        <<interface>>
        +calc_delta(ActionResult, ctx) int
    }
    Character *-- ReactionStrategy
    ReactionStrategy <|.. AchievementReaction
    ReactionStrategy <|.. DeadlineReaction
    ReactionStrategy <|.. SocialReaction
    ReactionStrategy <|.. CompetitiveReaction
    ReactionStrategy <|.. CaringReaction

    class Action {
        <<abstract>>
        +kind: ActionKind
        +execute(ctx) ActionResult
        #perform(ctx, notes)*
    }
    Action <|-- ResearchAction
    Action <|-- WriteAction
    Action <|-- TAAction
    Action <|-- RestAction
    Action <|-- DinnerAction
    Action <|-- CoffeeAction
    class WeekPlan {
        +add(Action) bool
        +undo() bool
    }
    WeekPlan o-- Action
    WeekPlanningState *-- WeekPlan

    class Condition {
        <<abstract>>
        +evaluate(ctx)* bool
    }
    Condition <|-- StatCondition
    Condition <|-- AffectionCondition
    Condition <|-- WeekCondition
    Condition <|-- FlagCondition
    Condition <|-- AndCondition
    Condition <|-- OrCondition
    Condition <|-- NotCondition
    AndCondition *-- Condition
    OrCondition *-- Condition
    NotCondition *-- Condition

    class Effect {
        <<abstract>>
        +apply(ctx)*
        +describe(ctx)* str
    }
    Effect <|-- StatEffect
    Effect <|-- AffectionEffect
    Effect <|-- FlagEffect
    Effect <|-- EffectList
    EffectList *-- Effect

    class Scene {
        -nodes: dict~id, DialogueNode~
        +node(id) DialogueNode
        +finalize()
    }
    class DialogueNode {
        <<abstract>>
        +is_checkpoint: bool
        +present(ctx)* LineView | ChoiceView | None
        +resolve(ctx, choice)* StepResult
    }
    Scene *-- DialogueNode
    DialogueNode <|-- LineNode
    DialogueNode <|-- ChoiceNode
    DialogueNode <|-- ConditionNode
    DialogueNode <|-- EffectNode
    ChoiceNode *-- Choice
    Choice *-- Effect
    ConditionNode *-- Condition
    EffectNode *-- Effect
    SceneState --> Scene

    class EndingJudge {
        +decide(ctx) Ending
    }
    EndingJudge *-- Ending
    Ending *-- Condition

    class GameMemento {
        +week: int
        +stats: dict
        +affection: dict
        +flags: frozenset
        +fired_events: frozenset
        +phase: Phase
        +scene_id: str
        +node_id: str
        +pending_scenes: tuple
        +to_dict() dict
        +from_dict(dict)$ GameMemento
    }
    class SaveManager {
        -checkpoints: list~GameMemento~
        +push_checkpoint(GameMemento)
        +pop_checkpoint() GameMemento
        +save_to_file(GameMemento, path) bool
        +load_from_file(path) GameMemento
    }
    SaveManager o-- GameMemento
    Game ..> GameMemento : 생성/복원
```

## 데이터 파일

씬, 이벤트, 엔딩은 코드가 아니라 `data/` 폴더의 텍스트 파일에 있습니다. 형식 설명은 각 파일 머리말에 있습니다. 조건식에 오타가 있거나 없는 노드를 가리키면 게임이 시작할 때 파일 이름과 줄 번호를 알려 줍니다.

| 파일 | 내용 |
|---|---|
| `data/scenes.txt` | 이벤트 씬 대본 12개 (대사, 선택지, 조건 분기) |
| `data/events.txt` | 어떤 조건에서 어떤 씬이 열리는지 |
| `data/endings.txt` | 엔딩 5개와 판정 조건 |

선택지 문구를 `문구 (대가)` 형태로 쓰면 괄호 안이 선택지 아래 설명으로 표시됩니다.

새 행동을 추가하려면 `Action`을 상속한 클래스를 만들고 `ActionCatalog`에 한 줄을 등록합니다. 인물의 반응 전략은 행동의 종류(`ActionKind`)만 보므로 고칠 필요가 없습니다.

## 소스 구성

| 파일 | 내용 | pygame 사용 |
|---|---|---|
| `main.py` | 옵션 처리와 시작 | |
| `gradlife/game.py` | 전체 관리, 메인 루프, 주간 진행 순서, 메멘토 생성과 복원 | O |
| `gradlife/states.py` | 다섯 가지 화면 상태 | O |
| `gradlife/ui.py` | 색, 글꼴, 줄바꿈, 버튼, 게이지, 인물 그림 | O |
| `gradlife/context.py` | 플레이어, 인물, 주차, 플래그 | |
| `gradlife/stats.py` | 스탯과 `ChangeObserver` 인터페이스 | |
| `gradlife/character.py` | 인물과 반응 전략 | |
| `gradlife/action.py` | 행동 6종과 일정 큐 | |
| `gradlife/condition.py`, `effect.py` | 조건식과 효과, 각각의 파서 | |
| `gradlife/dialogue.py` | 대화 노드와 씬 | |
| `gradlife/event.py`, `ending.py` | 이벤트 관리자, 엔딩 판정 | |
| `gradlife/memento.py` | 메멘토와 저장 관리자 | |
| `gradlife/loader.py` | 데이터 파일 읽기 | |
