# 클래스 다이어그램 (목표 설계)

리팩토링 후의 목표 구조입니다. 클래스는 네 계층으로 나뉩니다.

| 계층 | 클래스 |
|---|---|
| app | `Game` |
| view | `GameState`와 5개 상태, `Button`, `DialogueWidget`, `LineWidget`, `ChoiceWidget`, `Fonts`, `Portraits` |
| model | `GameContext`, `Stats`, `Character`, `ReactionStrategy`, `Action`, `TurnManager`, `SceneRunner`, 대화·조건·효과·이벤트·엔딩·메멘토 클래스 |
| io | `ResourceLocator`, `GameLoader`, `NodeParser`, `SceneBuilder`, `SaveFile` |

```mermaid
classDiagram
    %% ===================== app =====================
    class Game {
        -screen
        -fonts
        -ctx
        -turns
        -history
        -saveFile
        -state
        +__init__(locator)
        +run()
        -_frame(events, dt)
        +change_state(state)
        +checkpoint(phase, sceneId, nodeId)
        +rewind() bool
        +save() bool
        +load() bool
        +toast(message)
    }

    %% ===================== view =====================
    class GameState {
        <<abstract>>
        +buttons
        +enter(game)
        +handle_event(game, event)
        +update(game, dt)
        +draw(game, surface)*
    }
    class TitleState
    class WeekPlanningState {
        -plan
    }
    class WeekRunState {
        -report
    }
    class SceneState {
        -runner
        -widget
    }
    class EndingState {
        -ending
    }
    class Button {
        +rect
        +label
        +hotkey
        +enabled
        +handle(event) bool
        +draw(surface, fonts)
    }
    class DialogueWidget {
        <<abstract>>
        +draw(surface, fonts)*
        +handle_key(key)*
    }
    class LineWidget {
        -line
        -shown
    }
    class ChoiceWidget {
        -options
    }
    class Fonts {
        -regularPath
        -boldPath
        -scale
        +get(size, bold) Font
    }
    class Portraits {
        +get(charId, radius) Surface
    }

    %% ===================== model: observer =====================
    class ChangeObserver {
        <<interface>>
        +on_stat_changed(stat, old, new)
        +on_affection_changed(character, old, new)
        +on_week_changed(week)
        +on_flag_changed(flag)
    }
    class Observable {
        <<abstract>>
        -_observers
        +add_observer(observer)
        #_notify(callback)
    }
    class BoundedValue {
        -_value
        -_min
        -_max
        +value
        +change(amount) int
        +restore(value)
    }

    %% ===================== model: context =====================
    class GameContext {
        +TOTAL_WEEKS
        -_week
        -_flags
        +stats
        +characters
        +set_week(week)
        +set_flag(flag)
        +find_character(charId)
        +save_state() ContextState
        +restore_state(state)
    }
    class Stats {
        -_values
        +get(stat) int
        +change(stat, amount)
        +is_low(stat) bool
    }

    %% ===================== model: characters (Strategy) =====================
    class Character {
        <<abstract>>
        +id
        +name
        +role
        +color
        -_affection
        -_strategy
        +react(result, ctx) int
        +change_affection(amount)
        +on_week_changed(week)
        +comment(delta) str*
    }
    class Professor {
        +DEADLINE_WEEKS
        +on_week_changed(week)
    }
    class Senior
    class Rival
    class Junior
    class CharacterRegistry {
        +create_cast() list$
    }
    class ReactionStrategy {
        <<interface>>
        +label
        +is_alert
        +calc_delta(result, ctx) int*
    }
    class AchievementReaction
    class DeadlineReaction
    class SocialReaction
    class CompetitiveReaction
    class CaringReaction

    %% ===================== model: actions (Command, Template Method) =====================
    class Action {
        <<abstract>>
        +id
        +name
        +summary
        +kind
        +intensity
        +execute(ctx) ActionResult
        #_perform(ctx, notes)*
        #_exhausted(ctx) bool$
    }
    class ResearchAction
    class WriteAction
    class TAAction
    class RestAction
    class DinnerAction
    class CoffeeAction
    class ActionKind {
        <<enumeration>>
        WORK
        SERVICE
        SOCIAL
        REST
    }
    class ActionResult {
        <<dataclass>>
        +actionId
        +actionName
        +kind
        +intensity
        +delta
        +notes
    }
    class ActionCatalog {
        +actions
    }
    class WeekPlan {
        +SLOTS
        +items
        +full
        +add(action) bool
        +undo() bool
    }

    %% ===================== model: turn flow =====================
    class TurnManager {
        -ctx
        -events
        -endings
        -scenes
        -_pendingScenes
        +run_week(plan) WeekReport
        +advance() NextStep
        +next_scene() Scene
        +decide_ending() Ending
    }
    class WeekReport {
        +entries
    }
    class NextStep {
        <<enumeration>>
        PLAN_WEEK
        PLAY_SCENE
        SHOW_ENDING
    }

    %% ===================== model: dialogue =====================
    class SceneRunner {
        -scene
        -nodeId
        -ctx
        +finished
        +current_view()
        +next()
        +choose(index)
    }
    class Scene {
        +id
        +title
        -_nodes
        +start_id
        +node(nodeId) DialogueNode
    }
    class DialogueNode {
        <<abstract>>
        +id
        +is_checkpoint
        +present(ctx)*
        +resolve(ctx, choice)*
        +links()*
        +validate(ctx)*
    }
    class LineNode
    class ChoiceNode
    class ConditionNode
    class EffectNode
    class Choice {
        +text
        +cost
        +effect
        +next
    }
    class LineView {
        <<dataclass>>
        +speakerId
        +speaker
        +text
    }
    class ChoiceView {
        <<dataclass>>
        +options
    }

    %% ===================== model: rules (Composite) =====================
    class Condition {
        <<abstract>>
        +evaluate(ctx) bool*
        +validate(ctx)*
    }
    class AndCondition
    class OrCondition
    class NotCondition
    class StatCondition
    class AffectionCondition
    class WeekCondition
    class FlagCondition
    class Effect {
        <<abstract>>
        +apply(ctx)*
        +describe(ctx) str*
        +validate(ctx)*
    }
    class EffectList
    class StatEffect
    class AffectionEffect
    class FlagEffect

    %% ===================== model: events & endings =====================
    class EventManager {
        -_events
        -_fired
        -_dirty
        +add(event)
        +collect(ctx) list
        +fired
        +restore_fired(fired)
    }
    class GameEvent {
        +id
        +priority
        +once
        +sceneId
        -_condition
        +is_triggered(ctx) bool
    }
    class EndingJudge {
        +endings
        +add(ending)
        +decide(ctx) Ending
    }
    class Ending {
        +id
        +condition
        +title
        +text
    }

    %% ===================== model: memento =====================
    class GameMemento {
        <<dataclass>>
        +context
        +firedEvents
        +phase
        +sceneId
        +nodeId
        +pendingScenes
        +to_dict() dict
        +from_dict(data) GameMemento$
    }
    class ContextState {
        <<dataclass>>
        +week
        +stats
        +affection
        +flags
    }
    class CheckpointHistory {
        -_stack
        +count
        +push(memento)
        +pop() GameMemento
        +clear()
    }
    class DataError {
        <<exception>>
    }

    %% ===================== io =====================
    class ResourceLocator {
        -_resourceDir
        -_userDir
        +data_path(name) str
        +asset_path(name) str
        +save_path() str
    }
    class GameLoader {
        -locator
        -parsers
        +load_scenes() dict
        +load_events(manager)
        +load_endings(judge)
        +validate(scenes, events, endings, ctx)
    }
    class NodeParser {
        <<interface>>
        +kind
        +parse(nodeId, fields, builder)*
    }
    class LineParser
    class ChoiceParser
    class IfParser
    class DoParser
    class SceneBuilder {
        -_scene
        -_order
        +start(sceneId, title)
        +add(node)
        +build() Scene
    }
    class SaveFile {
        -path
        +write(memento) bool
        +read() GameMemento
    }

    %% ===================== relations: app =====================
    Game --> GameState : current state
    Game *-- GameContext : owns
    Game *-- TurnManager : owns
    Game *-- CheckpointHistory : owns
    Game *-- Fonts : owns
    Game --> SaveFile : saves/loads with
    Game ..> GameLoader : loads data at startup
    Game ..> GameMemento : creates/restores

    %% ===================== relations: view =====================
    GameState <|-- TitleState
    GameState <|-- WeekPlanningState
    GameState <|-- WeekRunState
    GameState <|-- SceneState
    GameState <|-- EndingState
    GameState o-- Button : has
    WeekPlanningState *-- WeekPlan : builds
    WeekPlanningState ..> ActionCatalog : lists actions
    WeekRunState --> WeekReport : shows
    SceneState *-- SceneRunner : drives
    SceneState *-- DialogueWidget : current widget
    DialogueWidget <|-- LineWidget
    DialogueWidget <|-- ChoiceWidget
    LineWidget --> LineView : renders
    ChoiceWidget --> ChoiceView : renders
    LineWidget ..> Portraits : draws avatar
    EndingState --> Ending : shows

    %% ===================== relations: observer =====================
    Observable --> ChangeObserver : notifies
    Observable <|-- Stats
    Observable <|-- Character
    Observable <|-- GameContext
    ChangeObserver <|.. EventManager
    ChangeObserver <|.. Character
    Stats "1" *-- "4" BoundedValue : stat values
    Character *-- BoundedValue : affection

    %% ===================== relations: context & characters =====================
    GameContext *-- Stats : owns
    GameContext "1" *-- "4" Character : owns
    CharacterRegistry ..> Character : creates
    Character <|-- Professor
    Character <|-- Senior
    Character <|-- Rival
    Character <|-- Junior
    Character o-- ReactionStrategy : current strategy
    Character ..> ActionResult : reacts to
    Professor ..> DeadlineReaction : switches on deadline weeks
    ReactionStrategy <|.. AchievementReaction
    ReactionStrategy <|.. DeadlineReaction
    ReactionStrategy <|.. SocialReaction
    ReactionStrategy <|.. CompetitiveReaction
    ReactionStrategy <|.. CaringReaction

    %% ===================== relations: actions =====================
    Action <|-- ResearchAction
    Action <|-- WriteAction
    Action <|-- TAAction
    Action <|-- RestAction
    Action <|-- DinnerAction
    Action <|-- CoffeeAction
    Action --> ActionKind : has
    Action ..> ActionResult : creates
    ActionCatalog "1" o-- "6" Action
    WeekPlan "1" o-- "0..2" Action

    %% ===================== relations: turn flow =====================
    TurnManager --> GameContext : updates
    TurnManager --> EventManager : collects events
    TurnManager --> EndingJudge : decides ending
    TurnManager ..> WeekPlan : runs
    TurnManager ..> WeekReport : creates
    TurnManager ..> NextStep : returns
    WeekReport o-- ActionResult

    %% ===================== relations: dialogue =====================
    SceneRunner --> Scene : plays
    Scene "1" *-- "*" DialogueNode
    DialogueNode <|-- LineNode
    DialogueNode <|-- ChoiceNode
    DialogueNode <|-- ConditionNode
    DialogueNode <|-- EffectNode
    LineNode ..> LineView : presents
    ChoiceNode ..> ChoiceView : presents
    ChoiceNode "1" *-- "*" Choice
    Choice *-- Effect
    ConditionNode *-- Condition
    EffectNode *-- Effect

    %% ===================== relations: composite =====================
    Condition <|-- AndCondition
    Condition <|-- OrCondition
    Condition <|-- NotCondition
    Condition <|-- StatCondition
    Condition <|-- AffectionCondition
    Condition <|-- WeekCondition
    Condition <|-- FlagCondition
    AndCondition *-- Condition : children
    OrCondition *-- Condition : children
    NotCondition *-- Condition : child
    Effect <|-- EffectList
    Effect <|-- StatEffect
    Effect <|-- AffectionEffect
    Effect <|-- FlagEffect
    EffectList *-- Effect : children

    %% ===================== relations: events & endings =====================
    EventManager "1" *-- "*" GameEvent
    GameEvent *-- Condition
    EndingJudge "1" *-- "*" Ending
    Ending *-- Condition

    %% ===================== relations: memento =====================
    GameContext ..> ContextState : creates/restores
    GameMemento *-- ContextState
    CheckpointHistory o-- GameMemento : stack
    SaveFile ..> GameMemento : serializes as JSON

    %% ===================== relations: io =====================
    GameLoader --> ResourceLocator : finds files
    GameLoader o-- NodeParser : by node kind
    GameLoader --> SceneBuilder : uses
    NodeParser <|.. LineParser
    NodeParser <|.. ChoiceParser
    NodeParser <|.. IfParser
    NodeParser <|.. DoParser
    NodeParser ..> SceneBuilder : adds nodes
    SceneBuilder ..> Scene : builds
    GameLoader ..> DataError : raises
```