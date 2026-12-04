# 시퀀스 다이어그램

정적 구조는 [class.md](class.md), 주(週) 단위 분기는 [activity.md](activity.md)에 있습니다. 여기서는 **객체 사이의 호출 순서**를 봅니다.

개요 한 장으로 전체 흐름을 먼저 보고, 이어서 각 장면을 자세히 나눠 그렸습니다. 참가자 이름은 클래스 이름을 그대로 씁니다.

## 1. 개요

메인 루프가 매 프레임 현재 화면(`GameState`)에 입력·갱신·그리기를 맡기고, 화면은 진행 규칙(`TurnManager`)에 다음 할 일을 묻습니다. model은 view를 모르고 `NextStep`만 돌려줍니다.

```mermaid
sequenceDiagram
    actor User
    participant Game
    participant State as GameState
    participant Turns as TurnManager
    User->>Game: run()
    loop 매 프레임 (60 FPS)
        User->>Game: 입력 이벤트
        Game->>State: handle_event / update / draw
        State->>Turns: 진행 요청 (run_week, advance ...)
        Turns-->>State: WeekReport / NextStep
        State->>Game: change_state(다음 화면)
    end
    Game-->>User: 종료
```

## 2. 시작과 새 게임

`GameLoader`가 데이터 파일을 읽어 `TurnManager`를 만들고, 첫 화면은 `TitleState`입니다. "새 게임"을 고르면 상태를 초기화하고 일정 짜기 화면으로 넘어갑니다.

```mermaid
sequenceDiagram
    actor User
    participant main
    participant Game
    participant Loader as GameLoader
    participant Turns as TurnManager
    participant Title as TitleState
    main->>Game: new Game(base, data, save)
    Game->>Loader: load()
    Loader->>Turns: new TurnManager(scenes, events, endings)
    Loader-->>Game: turns
    main->>Game: run()
    Game->>Title: enter()
    User->>Title: "새 게임"
    Title->>Game: new_game()
    Game->>Turns: reset()
    Title->>Game: change_state(WeekPlanningState)
```

## 3. 게임 루프 (한 프레임)

한 프레임은 **입력 → 갱신 → 그리기**입니다. 입력은 버튼이 먼저 집어가고(클릭·단축키), 남은 키/클릭만 화면이 직접 처리합니다. 상태 교체는 각 단계 뒤 `_apply_state_change()`로 반영됩니다(실행 중 교체 방지).

```mermaid
sequenceDiagram
    participant Game
    participant State as GameState
    participant Btn as Button
    Game->>Game: _apply_state_change()
    loop 각 입력 이벤트
        Game->>State: handle_event(game, event)
        State->>Btn: handle(event)
        alt 버튼이 처리함
            Btn-->>State: True (on_click 콜백 실행)
        else 처리 안 함
            State->>State: on_key / on_click
        end
        Game->>Game: _apply_state_change()
    end
    Game->>State: update(game, dt)
    Game->>State: draw(game, canvas)
```

## 4. 한 주 진행

행동 두 개를 큐(`WeekPlan`)에 담아 실행합니다. `run_week`는 각 행동을 실행(Command)하고 같은 결과에 인물마다 다르게 반응시킵니다(Strategy). "계속"을 누르면 `advance()`가 다음 화면을 정합니다.

```mermaid
sequenceDiagram
    actor User
    participant Plan as WeekPlanningState
    participant WP as WeekPlan
    participant Game
    participant Run as WeekRunState
    participant Turns as TurnManager
    participant Act as Action
    participant Char as Character
    loop 행동 2개 선택
        User->>Plan: 행동 선택
        Plan->>WP: add(action)
    end
    User->>Plan: "이번 주 시작"
    Plan->>Game: change_state(WeekRunState(plan))
    Run->>Turns: run_week(plan)
    loop 계획의 각 Action
        Turns->>Act: execute(ctx)
        Act-->>Turns: ActionResult
        Turns->>Char: react(result, ctx)
    end
    Turns-->>Run: WeekReport
    User->>Run: "계속"
    Run->>Game: advance()
    Game->>Turns: advance()
    alt 멘탈/체력 0 또는 16주 종료
        Turns-->>Game: SHOW_ENDING
    else 발생한 이벤트 있음
        Turns-->>Game: PLAY_SCENE
    else 평범한 다음 주
        Turns-->>Game: PLAN_WEEK
    end
    Game->>Game: change_state(다음 화면)
```

## 5. 이벤트 씬

`SceneRunner`(model)가 노드를 따라가고, `SceneState`(view)는 러너가 멈춘 곳을 그립니다. 되감기 지점 노드에 닿으면 체크포인트를 남기고, 씬이 끝나면 다시 `advance()`로 돌아갑니다.

```mermaid
sequenceDiagram
    actor User
    participant Scene as SceneState
    participant Runner as SceneRunner
    participant Node as DialogueNode
    participant Game
    Scene->>Runner: new SceneRunner(scene, ctx, node_id)
    Scene->>Scene: _present()
    opt 체크포인트 노드
        Scene->>Game: checkpoint(SCENE, scene_id, node_id)
    end
    loop 노드를 따라가며
        User->>Scene: 클릭/Space 또는 선택지
        alt 선택지 노드
            Scene->>Runner: choose(index)
        else 다음 줄
            Scene->>Runner: next()
        end
        Runner->>Node: resolve(ctx, choice)
        Node-->>Runner: StepResult(next)
        Scene->>Scene: _present()
    end
    Scene->>Game: advance()
```

## 6. 되감기와 저장·불러오기

되감기·저장·불러오기는 모든 진행 화면에서 됩니다(엔딩 화면 포함). 메멘토는 `TurnManager`(Originator)만 만들고 복원하며, `CheckpointHistory`와 `SaveFile`(Caretaker)은 보관만 합니다.

```mermaid
sequenceDiagram
    actor User
    participant State as GameState
    participant Game
    participant Hist as CheckpointHistory
    participant Turns as TurnManager
    participant Save as SaveFile
    Note over User,Save: 되감기
    User->>State: "되감기 (R)"
    State->>Game: rewind(REWIND_SKIP)
    Game->>Hist: rewind(skip_current)
    Hist-->>Game: GameMemento
    Game->>Turns: restore(memento)
    Game->>Game: change_state(그 시점 화면)
    Note over User,Save: 저장 / 불러오기
    User->>State: "저장"
    State->>Game: save_to_file()
    Game->>Turns: create_memento(PLANNING)
    Game->>Save: save(memento)
    User->>State: "불러오기"
    State->>Game: load_from_file()
    Game->>Save: load()
    Save-->>Game: GameMemento
    Game->>Turns: restore(memento)
```

## 7. 엔딩 판정

`EndingJudge`가 등록된 순서대로 조건을 평가해, 처음으로 맞는 엔딩을 고릅니다(Composite 조건식).

```mermaid
sequenceDiagram
    participant Ending as EndingState
    participant Turns as TurnManager
    participant Judge as EndingJudge
    participant Cond as Condition
    Ending->>Turns: decide_ending()
    Turns->>Judge: decide(ctx)
    loop 등록 순서대로 엔딩
        Judge->>Cond: evaluate(ctx)
        alt 조건 만족 (첫 만족에서 멈춤)
            Cond-->>Judge: True
            Judge-->>Turns: Ending
        end
    end
    Turns-->>Ending: Ending
```
