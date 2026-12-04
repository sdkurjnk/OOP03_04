# 클래스 다이어그램

한 장에 모든 클래스를 그리면 읽기 어려워서 **개요 1장**과 **패턴별 그림 8장**으로 나눴습니다.

- 개요는 핵심 클래스만 계층(model / io / view)으로 묶어 보여 주고, 핵심 데이터 멤버와 대표 메서드를 적었습니다.
- 패턴별 그림에는 그 패턴에 참여하는 클래스와 핵심 메서드만 넣었습니다.
- 데이터만 담는 작은 클래스(`LineView`, `Reaction`, `StepResult` 등)와 열거형은 필요한 그림에만 넣었습니다.
- 개요의 `<<abstract>>` 클래스(`GameState`, `Character`)는 **구체 서브클래스의 대표(자리표시자)**입니다. 실제로 동작하는 건 구체 클래스이니, 읽을 때 `GameState`는 `TitleState`·`SceneState`… 로, `Character`는 `Professor`·`Senior`… 로 바꿔 읽으면 됩니다(다형성). 서브클래스 목록은 각 패턴 절에 있습니다.

| 계층 | 하는 일 | pygame |
|---|---|---|
| model | 게임 규칙과 상태 | 사용 안 함 |
| io | 데이터 파일 읽기, 저장 파일, 파일 위치 | 사용 안 함 |
| view | 화면 그리기와 입력 | 사용 |
| `Game` | 세 계층을 조립하고 메인 루프를 돎 | 사용 |

## 1. 개요

```mermaid
classDiagram
    direction LR
    class Game {
        +FPS: int
        +TOAST_SECONDS: float
        +state: GameState
        +turns: TurnManager
        +running: bool

        +run()
        +change_state(state)
        +advance()
        +frame(events, dt)
    }

    namespace view {
        class GameState {
            <<abstract>>
            +buttons: list~Button~
            +handle_event(game, event)
            +update(game, dt)
            +draw(game, surface)*
        }
        class Button {
            +label: str
            +hotkeys
            +enabled: bool
            +handle(event) bool
        }
        class Profiles {
            -originals: dict
            -scaled: dict
            +get(char_id, radius) Surface
            +draw(surface, fonts, center, radius, char_id)
        }
    }

    namespace model {
        class TurnManager {
            +ctx: GameContext
            -pending_scenes: deque~str~
            +run_week(plan) WeekReport
            +create_memento(phase, scene_id, node_id) GameMemento
            +restore(memento)
        }
        class GameContext {
            +stats: Stats
            +characters: CharacterRegistry
            -week: int
            -flags: set~str~
            +save_state() ContextState
            +restore_state(state)
        }
        class Stats {
            -values: dict
            +get(stat) int
            +change(stat, amount)
        }
        class Character {
            <<abstract>>
            +id: str
            +name: str
            -affection: BoundedValue
            -strategy: ReactionStrategy
            +react(result, ctx) int
            +comment(delta)* str
        }
        class WeekPlan {
            +items: list~Action~
            +add(action) bool
            +undo() bool
        }
        class EventManager {
            -events: list~GameEvent~
            -fired: set~str~
            -dirty: bool
            +collect(ctx) list
        }
        class EndingJudge {
            +endings: list~Ending~
            +decide(ctx) Ending
        }
        class Scene {
            +id: str
            +title: str
            -nodes: dict
            +node(id) DialogueNode
        }
        class SceneRunner {
            +scene: Scene
            +node_id: str
            +view
            +next()
            +choose(index)
        }
        class CheckpointHistory {
            -mementos: deque~GameMemento~
            +push(memento)
            +rewind(skip_current) GameMemento
        }
        class Action {
            <<abstract>>
            +kind: ActionKind
            +execute(ctx) ActionResult
        }
        class ReactionStrategy {
            <<abstract>>
            +label: str
            +is_alert: bool
            +calc_delta(result, ctx)* int
        }
        class DialogueNode {
            <<abstract>>
            +id: str
            +is_checkpoint: bool
            +present(ctx)* view
            +resolve(ctx, choice)* StepResult
        }
        class Condition {
            <<abstract>>
            +evaluate(ctx)* bool
        }
        class Effect {
            <<abstract>>
            +apply(ctx)*
        }
    }

    namespace io {
        class GameLoader {
            -data_dir: str
            +load() TurnManager
        }
        class SaveFile {
            +path: str
            +save(memento) bool
            +load() GameMemento
        }
        class ResourceLocator {
            +resource_dir: str
            +user_dir: str
            +detect()$ ResourceLocator
            +save_path() str
        }
    }

    Game --> GameState : current screen
    Game *-- TurnManager
    Game *-- CheckpointHistory
    Game *-- SaveFile
    Game *-- Profiles
    Game ..> GameLoader : loads data
    GameState o-- Button
    GameState ..> TurnManager : asks for next step
    GameState ..> SceneRunner : plays scene

    TurnManager *-- GameContext
    TurnManager *-- EventManager
    TurnManager *-- EndingJudge
    TurnManager *-- Scene
    TurnManager ..> WeekPlan : runs
    GameContext *-- Stats
    GameContext *-- Character
    SceneRunner --> Scene
    WeekPlan o-- Action : queued commands
    Character --> ReactionStrategy : uses
    Scene *-- DialogueNode : nodes by id
    EndingJudge ..> Condition : evaluates
    EventManager ..> Condition : filters
    DialogueNode ..> Condition
    DialogueNode ..> Effect

    GameLoader ..> TurnManager : creates
    ResourceLocator ..> GameLoader : data folder
```

화살표는 view → model, io → model 방향으로만 갑니다. model은 view와 io를 모릅니다.

## 2. State: 화면 전환

```mermaid
classDiagram
    class Game {
        +change_state(state)
        +advance()
        +frame(events, dt)
    }
    class GameState {
        <<abstract>>
        +REWIND_SKIP
        +enter(game)
        +handle_event(game, event)
        +update(game, dt)
        +draw(game, surface)*
    }
    class Button {
        +hotkeys
        +handle(event) bool
    }
    Game --> GameState : current
    GameState o-- Button
    GameState <|-- TitleState
    GameState <|-- WeekPlanningState
    GameState <|-- WeekRunState
    GameState <|-- SceneState
    GameState <|-- EndingState
```

`Game`은 지금 상태에 입력과 그리기를 맡깁니다. 버튼은 클릭과 단축키를 함께 처리합니다.

## 3. Command와 Template Method: 행동과 일정

```mermaid
classDiagram
    class Action {
        <<abstract>>
        +kind: ActionKind
        +execute(ctx) ActionResult
        #_perform(ctx, notes)*
    }
    class WeekPlan {
        +items
        +add(action) bool
        +undo() bool
    }
    class TurnManager {
        +run_week(plan) WeekReport
    }
    class ActionCatalog {
        +actions
    }
    ActionCatalog o-- Action
    WeekPlan o-- Action : queued commands
    TurnManager ..> WeekPlan : executes
    Action ..> ActionResult : creates
    Action <|-- ResearchAction
    Action <|-- WriteAction
    Action <|-- TAAction
    Action <|-- RestAction
    Action <|-- DinnerAction
    Action <|-- CoffeeAction
```

행동은 일정 큐(`WeekPlan`)에 담겼다가 실행되고, 실행 전에 취소할 수 있습니다(Command). `execute()`는 실행 전후 스탯 차이를 공통으로 계산하고, 각 행동은 `_perform()`만 구현합니다(Template Method).

## 4. Strategy: 인물의 반응

```mermaid
classDiagram
    class Character {
        <<abstract>>
        +react(result, ctx) int
        +comment(delta)* str
        +on_week_changed(week)
    }
    class ReactionStrategy {
        <<abstract>>
        +label
        +is_alert
        +calc_delta(result, ctx)* int
    }
    Character --> ReactionStrategy : uses
    Character <|-- Professor
    Character <|-- Senior
    Character <|-- Rival
    Character <|-- Junior
    ReactionStrategy <|-- AchievementReaction
    ReactionStrategy <|-- DeadlineReaction
    ReactionStrategy <|-- SocialReaction
    ReactionStrategy <|-- CompetitiveReaction
    ReactionStrategy <|-- CaringReaction
    Professor ..> DeadlineReaction : switches in deadline weeks
```

같은 행동 결과에도 인물마다 호감도 변화가 다릅니다. 교수는 마감 주간(7, 8, 15, 16주)에 전략을 `DeadlineReaction`으로 바꿉니다.

## 5. Observer: 변화 알림

```mermaid
classDiagram
    class ChangeObserver {
        <<interface>>
        +on_stat_changed(stat, old, new)
        +on_affection_changed(character, old, new)
        +on_week_changed(week)
        +on_flag_changed(flag)
    }
    class Observable {
        +add_observer(observer)
        #_notify(call)
    }
    class EventManager {
        +collect(ctx) list
    }
    Observable o-- ChangeObserver : observers
    Observable <|-- Stats
    Observable <|-- GameContext
    Observable <|-- Character
    ChangeObserver <|.. EventManager
    ChangeObserver <|.. Character
```

`Stats`, `Character`, `GameContext`가 변화를 알리고, `EventManager`와 인물이 구독합니다. `EventManager`는 "변화 있음"만 표시해 두고 주 진행 단계에서 한 번만 이벤트를 검사합니다. 인물은 주차 변화를 받아 태도를 바꿉니다.

## 6. Composite: 조건과 효과

```mermaid
classDiagram
    class Condition {
        <<abstract>>
        +evaluate(ctx)* bool
        +validate(ctx)
    }
    Condition <|-- StatCondition
    Condition <|-- AffectionCondition
    Condition <|-- WeekCondition
    Condition <|-- FlagCondition
    Condition <|-- AndCondition
    Condition <|-- OrCondition
    Condition <|-- NotCondition
    AndCondition o-- Condition
    OrCondition o-- Condition
    NotCondition o-- Condition

    class Effect {
        <<abstract>>
        +apply(ctx)*
        +describe(ctx)* str
        +validate(ctx)
    }
    Effect <|-- StatEffect
    Effect <|-- AffectionEffect
    Effect <|-- FlagEffect
    Effect <|-- EffectList
    EffectList o-- Effect
```

`research >= 45 and not (flag x)` 같은 조건식과 `mental +10, professor -5` 같은 효과 묶음을 하나처럼 다룹니다. `validate()`도 자식에게 넘겨서, 계산되지 않는 쪽의 오타까지 시작할 때 잡습니다.

## 7. Memento: 되감기와 저장

```mermaid
classDiagram
    class TurnManager {
        +create_memento(phase, scene_id, node_id) GameMemento
        +restore(memento)
    }
    class GameContext {
        +save_state() ContextState
        +restore_state(state)
    }
    class GameMemento {
        +context: ContextState
        +fired_events
        +pending_scenes
        +phase
        +scene_id
        +node_id
    }
    class CheckpointHistory {
        +push(memento)
        +rewind(skip_current) GameMemento
    }
    class SaveFile {
        +save(memento) bool
        +load() GameMemento
    }
    TurnManager ..> GameMemento : creates / restores
    GameContext ..> ContextState : creates / restores
    GameMemento *-- ContextState
    CheckpointHistory o-- GameMemento : caretaker
    SaveFile ..> GameMemento : caretaker (JSON)
```

메멘토는 `TurnManager`(Originator)만 만들고 복원합니다. `CheckpointHistory`와 `SaveFile`(Caretaker)은 내용을 보지 않고 보관하거나 파일로 옮기기만 합니다.

## 8. Factory: 데이터로 객체 만들기

```mermaid
classDiagram
    class GameLoader {
        +load() TurnManager
        +validate(turns)$
    }
    class NodeParser {
        <<abstract>>
        +kind
        +parse(node_id, parts)* DialogueNode
    }
    class SceneBuilder {
        +start_scene(id, title)
        +add_node(node)
        +add_choice(choice)
    }
    class CharacterRegistry {
        +CAST
        +find(id) Character
    }
    GameLoader ..> NodeParser : picks by kind
    GameLoader ..> SceneBuilder : uses
    NodeParser <|-- LineParser
    NodeParser <|-- ChoiceParser
    NodeParser <|-- IfParser
    NodeParser <|-- DoParser
    NodeParser ..> DialogueNode : creates
    SceneBuilder ..> Scene : builds
    CharacterRegistry ..> Character : creates
```

새 노드 종류는 `NodeParser` 서브클래스 하나, 새 인물은 `Character` 서브클래스 하나를 만들고 등록표에 한 줄만 추가하면 됩니다.

## 9. 대화 그래프

```mermaid
classDiagram
    class Scene {
        +id
        +title
        +node(id) DialogueNode
    }
    class DialogueNode {
        <<abstract>>
        +is_checkpoint
        +present(ctx)* view
        +resolve(ctx, choice)* StepResult
    }
    class SceneRunner {
        +view
        +finished
        +next()
        +choose(index)
    }
    Scene *-- DialogueNode : nodes by id
    DialogueNode <|-- LineNode
    DialogueNode <|-- ChoiceNode
    DialogueNode <|-- ConditionNode
    DialogueNode <|-- EffectNode
    ChoiceNode *-- Choice
    Choice --> Effect
    ConditionNode --> Condition
    EffectNode --> Effect
    SceneRunner --> Scene : walks
    SceneState *-- SceneRunner
```

노드는 보여 줄 것(`present`)과 다음 노드(`resolve`)만 알려 줍니다. `SceneRunner`(model)가 노드를 따라가고, `SceneState`(view)는 `runner.view`를 그리기만 합니다. pygame은 이벤트 루프가 계속 돌아야 해서 노드가 입력을 기다리며 멈출 수 없기 때문입니다.