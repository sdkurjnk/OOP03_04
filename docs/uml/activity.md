# 액티비티 다이어그램

한 주의 흐름입니다. 검은 원은 시작, 이중 원은 끝, 마름모는 분기입니다.

```mermaid
flowchart TD
    Start((" ")) --> Title[Title screen]
    Title --> Menu{Menu selection}
    Menu -->|New Game| Init[Initialize new game]
    Menu -->|Continue| Load[Load save file]
    Init --> Week
    Load --> Week

    Week["Start week<br/>(update character attitudes, save checkpoint)"] --> Plan[Plan schedule with 2 actions]
    Plan -.- PlanNote["Before running:<br/>cancel action, save, load, or rewind"]
    Plan --> Run["Run schedule<br/>(stat changes, character reactions)"]
    Run --> C1{"Mental or Stamina at 0?"}

    C1 -->|yes| Collapse["Ending screen (collapsed)"]
    C1 -->|no| Ev{"Any triggered event?"}
    Ev -->|yes| Scene["Play event scene<br/>(dialogue, choices, effects)"]
    Scene --> C2{"Mental or Stamina at 0?"}
    C2 -->|yes| Collapse
    C2 -->|no| Ev
    Ev -->|no| W{"Before week 16?"}
    W -->|"yes: next week"| Week
    W -->|no| Decide["Decide ending<br/>(check conditions in order)"]
    Decide --> Ending[Ending screen]

    Collapse --> End1(((" ")))
    Ending --> End2(((" ")))

    classDef startNode fill:#000,stroke:#000
    classDef endNode fill:#000,stroke:#000
    classDef note fill:#fff8c4,stroke:#c9b458,stroke-dasharray: 4 3
    class Start startNode
    class End1,End2 endNode
    class PlanNote note
```