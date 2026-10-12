# ER Diagram

```mermaid
erDiagram

    USERS {
        INTEGER user_id PK
        TEXT student_number UK
        TEXT first_name
        TEXT last_name
        TEXT created_at
    }

    SESSIONS {
        INTEGER session_id PK
        TEXT title UK
        TEXT status
        TEXT start_time
        TEXT end_time
    }

    QUESTIONS {
        INTEGER question_id PK
        TEXT question_text
    }

    QUESTION_OPTIONS {
        INTEGER option_id PK
        INTEGER question_id FK
        TEXT option_label
        TEXT option_text
        INTEGER is_correct
    }

    SESSION_QUESTIONS {
        INTEGER session_id PK,FK
        INTEGER question_id PK,FK
        INTEGER question_order
    }

    ANSWERS {
        INTEGER answer_id PK
        INTEGER user_id FK
        INTEGER session_id FK
        INTEGER question_id FK
        INTEGER selected_option_id FK
        TEXT answered_at
    }

    USERS ||--o{ ANSWERS : submits
    SESSIONS ||--o{ SESSION_QUESTIONS : contains
    QUESTIONS ||--o{ SESSION_QUESTIONS : assigned_to
    QUESTIONS ||--|{ QUESTION_OPTIONS : has
    SESSION_QUESTIONS ||--o{ ANSWERS : receives
    QUESTION_OPTIONS o|--o{ ANSWERS : selected_as
```

## Web Interface Extension

The diagram above describes the original six-table quiz model. The diagram below shows the additional tables and their connections to that model. `APP_SETTINGS` holds application configuration and has no foreign-key relationship to the quiz tables. Original `ANSWERS` remain historical; real web answers are stored in `QUIZ_RESPONSES`.

```mermaid
erDiagram
    APP_SETTINGS {
        TEXT key PK
        TEXT value
    }
    QUIZ_SCHEDULE {
        INTEGER session_id PK,FK
        TEXT opens_at
        TEXT closes_at
        INTEGER duration_minutes
        INTEGER published
    }
    QUIZ_ATTEMPTS {
        INTEGER attempt_id PK
        INTEGER user_id FK
        INTEGER session_id FK
        TEXT started_at
        TEXT deadline
        TEXT submitted_at
    }
    QUIZ_ATTEMPT_ITEMS {
        INTEGER attempt_id PK,FK
        INTEGER question_id PK,FK
        INTEGER position
        TEXT question_text
        TEXT options_json
        INTEGER correct_option_id FK
    }
    QUIZ_RESPONSES {
        INTEGER attempt_id PK,FK
        INTEGER question_id PK,FK
        INTEGER selected_option_id FK
        TEXT answered_at
    }
    USERS ||--o{ QUIZ_ATTEMPTS : takes
    SESSIONS ||--o| QUIZ_SCHEDULE : schedules
    SESSIONS ||--o{ QUIZ_ATTEMPTS : receives
    QUIZ_ATTEMPTS ||--o{ QUIZ_ATTEMPT_ITEMS : snapshots
    QUESTIONS ||--o{ QUIZ_ATTEMPT_ITEMS : copied_into
    QUESTION_OPTIONS ||--o{ QUIZ_ATTEMPT_ITEMS : correct_for
    QUIZ_ATTEMPT_ITEMS ||--o| QUIZ_RESPONSES : receives
    QUESTION_OPTIONS o|--o{ QUIZ_RESPONSES : selected_as
```

Additional composite constraints:

- An attempt's `(user_id, session_id)` is unique.
- `(attempt_id, position)` is unique in `quiz_attempt_items`.
- Each response's `(attempt_id, question_id)` references the corresponding attempt item.
- `(question_id, selected_option_id)` references a valid option for that question; a NULL selection is allowed.
- `(question_id, correct_option_id)` references the question's option in the snapshot table.

`ER_DIAGRAM.svg` now shows all 11 tables in two sections, including the web extension. Gray reference boxes repeat core table names to keep relationships readable; they are not additional tables. The SVG uses standard shapes and text without HTML elements or external stylesheets.
