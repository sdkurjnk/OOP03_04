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
| Observer | `Observable` ← `Stats`, `Character`, `GameContext` / `ChangeObserver` ← `EventManager`, `Character` | 변화를 알리는 쪽과 받는 쪽을 분리. 이벤트 관리자는 검사 시점을, 인물은 주차 변화를 앎 |
| Composite | `Condition` ← `AndCondition`, `OrCondition`, `NotCondition` / `Effect` ← `EffectList` | 조건식과 효과 묶음을 하나처럼 다룸. 검사(`validate`)도 자식에게 넘김 |
| Memento | `GameMemento`, `ContextState`, `TurnManager`(Originator), `CheckpointHistory`·`SaveFile`(Caretaker) | 되감기 체크포인트와 파일 저장 |
| Template Method | `Action.execute()` → `_perform()` | 실행 전후 스탯 차이를 공통으로 계산 |
| Factory | `NodeParser` ← 노드 종류별 파서 4개, `CharacterRegistry` | 데이터 파일의 노드 종류, 인물 id로 객체를 만듦. 새 종류는 클래스 하나와 등록 한 줄로 추가 |

## 처음 설계에서 바꾼 점

| 처음 설계의 문제 | 바꾼 내용 |
|---|---|
| Observer가 `Stats`에만 붙어 호감도 이벤트를 감지할 수 없음 | `ChangeObserver`가 스탯, 호감도, 주차, 플래그 변화를 모두 받음 |
| `isTriggered(Player)`로는 호감도와 주차를 볼 수 없음 | 플레이어, 인물, 주차, 플래그를 묶은 `GameContext`를 넘김 |
| 스탯이 바뀔 때마다 이벤트가 검사되어 중복 발생 | 관찰자는 "변화 있음"만 표시하고, `TurnManager.advance()`가 이벤트 확인 단계에서 한 번만 `collect()` |
| `Action`과 `Character.react()`를 잇는 주체가 없음 | `TurnManager.run_week()`가 행동을 실행하고 `ActionResult`를 모든 인물에게 전달 |
| 인물 서브클래스와 전략의 역할이 겹침 | 전략은 호감도 계산, 서브클래스는 말투와 주차별 전략 교체를 담당 |
| 대화 노드를 Composite라고 부름 | 대화는 id로 연결된 그래프로 두고, Composite는 `Condition`과 `Effect`에 적용 |
| `Action`에 큐나 취소가 없어 Command라 하기 어려움 | `WeekPlan` 큐에 담고 실행 전 취소 |
| 메멘토에 대화 위치와 발생한 이벤트가 없음 | 씬 id, 노드 id, 대기 중인 씬, 발생한 이벤트, 플래그를 저장. 스탯은 관찰자 목록을 뺀 값만 저장 |
| `SaveManager`가 메멘토를 직접 생성 | `TurnManager`가 만들고 복원, `CheckpointHistory`와 `SaveFile`은 보관만 함 |
| `Condition`, `Effect` 정의 없음 | 클래스 계층과 문자열 파서를 구현 |
| 엔딩을 고르는 주체가 없음 | `EndingJudge`가 `data/endings.txt` 순서대로 판정 |
| 노드의 `show()`가 화면을 직접 그림 | 노드는 보여 줄 내용(`present`)과 다음 노드(`resolve`)만 알려 주고, `SceneRunner`가 노드를 따라가며, 그리기와 입력은 `SceneState`가 담당 |

마지막 항목은 pygame 때문에 필요했습니다. pygame은 매 프레임 이벤트 루프가 돌아야 해서 노드가 입력을 기다리며 멈출 수 없습니다.

## 리팩토링

처음 구현은 `Game`과 화면 코드에 게임 규칙이 섞여 있었습니다. 동작은 그대로 두고 아래처럼 나눴습니다. 바꿀 때마다 테스트와, 같은 입력을 넣었을 때 바꾸기 전과 상태·화면이 같은지 비교해서 확인했습니다.

| 바꾸기 전 | 바꾼 뒤 |
|---|---|
| 모든 모듈이 `gradlife/` 한 폴더에 있음 | `model`(규칙, pygame 없음), `io`(파일), `view`(화면) 세 패키지로 나눔 |
| `Game`이 주간 진행 규칙, 데이터 읽기, 메멘토 생성을 모두 맡음 | 규칙과 메멘토는 `TurnManager`, 데이터 읽기와 검사는 `GameLoader`가 맡고, `Game`은 화면만 바꿈 |
| 화면(`WeekRunState`, `SceneState`)이 행동 실행과 대화 진행을 직접 함 | `TurnManager.run_week()`와 `SceneRunner`가 하고, 화면은 결과(`WeekReport`, `runner.view`)를 그리기만 함 |
| 관찰자 목록과 값 범위 맞추기가 클래스마다 중복 | `Observable`, `BoundedValue`로 모음 |
| 화면이 `label == "마감 예민"`, `<= 25`처럼 규칙을 직접 판단 | `is_alert`, `Stats.is_low()`, `Stats.collapsed`로 model에 둠 |
| 버튼 기능을 `on_key`에서 한 번 더 연결 | `Button(hotkeys=...)` 하나로 클릭과 단축키 처리 |
| 씬 파일 읽기가 `if kind == ...` 분기 하나로 되어 있음 | `NodeParser` 서브클래스와 `SceneBuilder`로 나눔 |
| Windows에서 글자가 흐리고, 실행 파일에서 데이터를 못 찾음 | DPI 배율에 맞춰 그리는 `Canvas`, 실행 방식에 맞게 경로를 고르는 `ResourceLocator` |
| 씬 안의 오타가 그 씬을 볼 때가 되어서야 오류로 나옴 | 모든 조건, 효과, 화자를 시작할 때 `validate()`로 검사 |

## 유스케이스 다이어그램

[`uml/usecase.md`](uml/usecase.md)를 참고하세요.

## 액티비티 다이어그램

[`uml/activity.md`](uml/activity.md)를 참고하세요.

## 클래스 다이어그램

전체 구조는 아래와 같습니다. 패턴별 자세한 그림 8장은 [`uml/class.md`](uml/class.md)에 있습니다.

```mermaid
classDiagram
    direction LR
    class Game

    namespace view {
        class GameState {
            <<abstract>>
        }
        class Button
        class Portraits
    }

    namespace model {
        class TurnManager
        class GameContext
        class Stats
        class Character {
            <<abstract>>
        }
        class WeekPlan
        class EventManager
        class EndingJudge
        class Scene
        class SceneRunner
        class CheckpointHistory
    }

    namespace io {
        class GameLoader
        class SaveFile
        class ResourceLocator
    }

    Game --> GameState : current screen
    Game *-- TurnManager
    Game *-- CheckpointHistory
    Game *-- SaveFile
    Game *-- Portraits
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

    GameLoader ..> TurnManager : creates
    ResourceLocator ..> GameLoader : data folder
```

## 데이터 파일

씬, 이벤트, 엔딩은 코드가 아니라 `data/` 폴더의 텍스트 파일에 있습니다. 형식 설명은 각 파일 머리말에 있습니다. 조건식에 오타가 있거나 없는 노드를 가리키면 게임이 시작할 때 파일 이름과 줄 번호를 알려 줍니다.

| 파일 | 내용 |
|---|---|
| `data/scenes.txt` | 이벤트 씬 대본 12개 (대사, 선택지, 조건 분기) |
| `data/events.txt` | 어떤 조건에서 어떤 씬이 열리는지 |
| `data/endings.txt` | 엔딩 5개와 판정 조건 |

선택지 문구를 `문구 (대가)` 형태로 쓰면 괄호 안이 선택지 아래 설명으로 표시됩니다.

새 행동을 추가하려면 `Action`을 상속한 클래스를 만들고 `ActionCatalog`에 한 줄을 등록합니다. 인물의 반응 전략은 행동의 종류(`ActionKind`)만 보므로 고칠 필요가 없습니다. 새 인물은 `Character`를 상속한 클래스를 만들고 `CharacterRegistry.CAST`에, 새 대화 노드 종류는 `NodeParser`를 상속한 클래스를 만들고 `NODE_PARSERS`에 등록합니다.

## 소스 구성

| 파일 | 내용 | pygame 사용 |
|---|---|---|
| `main.py` | 옵션 처리와 시작, 오류 메시지 창 | |
| `gradlife/game.py` | 세 계층 조립, 메인 루프, 화면 전환, 되감기와 저장 | O |
| **`gradlife/view/`** | **화면과 입력** | |
| `states.py` | 다섯 가지 화면 상태 | O |
| `ui.py` | 색, 글꼴, `Canvas`, 줄바꿈, 버튼, 게이지, 인물 그림 | O |
| `display.py` | 화면 배율(DPI) 처리 | O |
| **`gradlife/model/`** | **게임 규칙과 상태** | |
| `turn.py` | 주간 진행 규칙(`TurnManager`)과 결과 보고 | |
| `context.py` | 스탯, 인물, 주차, 플래그를 묶은 게임 세계 | |
| `stats.py` | 스탯, `ChangeObserver`, `Observable`, `BoundedValue` | |
| `character.py` | 인물, 반응 전략, `CharacterRegistry` | |
| `action.py` | 행동 6종과 일정 큐 | |
| `condition.py`, `effect.py` | 조건식과 효과, 각각의 파서 | |
| `dialogue.py` | 대화 노드, 씬, `SceneRunner` | |
| `event.py`, `ending.py` | 이벤트 관리자, 엔딩 판정 | |
| `memento.py` | 메멘토와 `CheckpointHistory` | |
| `errors.py` | `DataError` | |
| **`gradlife/io/`** | **파일** | |
| `loader.py` | 데이터 파일 읽기(`NodeParser`, `SceneBuilder`, `GameLoader`) | |
| `save_file.py` | 저장 파일(JSON) | |
| `resources.py` | 데이터, 그림, 저장 파일 위치(`ResourceLocator`) | |

## 테스트

```bash
python tests/test.py
```

창을 띄우지 않고(SDL dummy 드라이버) 실제 게임 루프에 키 입력을 넣어 끝까지 플레이해 보는 테스트와, 진행 규칙·메멘토·데이터 검사를 pygame 없이 확인하는 테스트가 있습니다. GitHub에 PR을 올리면 자동으로 실행됩니다.
