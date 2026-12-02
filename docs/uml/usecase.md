# 유스케이스 다이어그램

Mermaid에는 유스케이스 다이어그램이 없어 순서도로 표현했습니다. `«actor»` 상자는 액터, 둥근 상자는 유스케이스, 바깥 상자는 시스템 경계입니다.

```mermaid
flowchart LR
    Player["«actor»<br/>Player"]

    subgraph System["Grad Life"]
        direction TB
        UC_New(["Start New Game"])
        UC_Continue(["Continue Saved Game"])
        UC_Plan(["Plan Weekly Schedule"])
        UC_Undo(["Cancel Scheduled Action"])
        UC_Run(["Run Weekly Schedule"])
        UC_Result(["View Results and Reactions"])
        UC_Scene(["Play Event Scene"])
        UC_Choice(["Make a Choice"])
        UC_Rewind(["Rewind to Last Checkpoint"])
        UC_Save(["Save Game"])
        UC_Load(["Load Game"])
        UC_Ending(["View Ending"])
    end

    Player --- UC_New
    Player --- UC_Continue
    Player --- UC_Plan
    Player --- UC_Run
    Player --- UC_Scene
    Player --- UC_Rewind
    Player --- UC_Save
    Player --- UC_Load
    Player --- UC_Ending

    UC_Undo -. "«extend»" .-> UC_Plan
    UC_Run -. "«include»" .-> UC_Result
    UC_Scene -. "«extend»" .-> UC_Run
    UC_Choice -. "«extend»" .-> UC_Scene
    UC_Continue -. "«include»" .-> UC_Load
```