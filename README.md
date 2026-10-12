# SQL Quiz Database Project

## What does this project do?

This project stores quiz data in SQLite. It keeps students, sessions, questions, options, and answers. SQL queries show quiz progress, results, and student rankings.

A Flask web interface lets students take quizzes. An administrator can add students and questions, create sessions, and set quiz dates and durations.

## How to run

Python 3.9 or later is required. Open a terminal in the project folder.

The submitted `quiz.db` already contains data. You can open it directly in DB Browser for SQLite.

To start the web interface:

```bash
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5050** in a browser. Keep the application running while using the site. Stop it with Ctrl+C in the terminal or the Stop button in PyCharm.

Students sign in with a registered student number. Administrators use **http://127.0.0.1:5050/admin/login**. A new database requires initial administrator password setup; an existing database uses its configured administrator password.

If `quiz.db` does not exist, create the sample database first:

```bash
python seed.py
```

`seed.py` creates the tables from `schema.sql`, then adds sample data. If the database already contains data, the script leaves it unchanged. It finds its files using the script's own folder.

### Administrator login for the submitted project

- Login page: **http://127.0.0.1:5050/admin/login**
- Administrator password: **`12345678`**
- No administrator username is required.

Start `app.py` before opening the login page. These credentials are for the configured administrator account in the submitted `quiz.db`.

For more instructions, read `WEB_GUIDE.md`.

## Files in the project

| File or folder | Purpose |
|---|---|
| `quiz.db` | Stores the actual data |
| `schema.sql` | Creates the six core tables, relationships, constraints, and indexes |
| `seed.py` | Creates the sample data |
| `queries.sql` | Ten reports for the sample data |
| `integrity_tests.sql` | Nine invalid operations used to test database rules |
| `test_project.py` | Runs 28 database checks |
| `TEST_RESULTS.txt` | Database test results |
| `ER_DIAGRAM.md` | Diagram source showing the table relationships |
| `ER_DIAGRAM.svg` | Visual diagram of all 11 tables |
| `app.py` | Runs the web application and its database operations |
| `app_schema.sql` | Creates the five additional web tables |
| `templates/` | HTML pages for students and administrators |
| `static/` | CSS styles and JavaScript for the quiz |
| `requirements.txt` | Lists the Python package needed for the web interface |
| `test_app.py` | Runs 13 web integration tests with temporary databases |
| `web_queries.sql` | Three reports for quizzes taken through the web interface |
| `WEB_GUIDE.md` | English instructions for using the application |
| `README.md` | Explains setup, data, scoring, queries, and tests |

## Sample data

A fresh sample database contains:

| Data | Number of records |
|---|---:|
| Users | 50 |
| Sessions | 5 |
| Questions | 100 |
| Options | 400 |
| Session-question links | 100 |
| Sample answers | 1,688 |

Each initial session has 20 questions. The 100 questions assigned to sessions are distinct. Each question has four options and one correct option. The sample answers are generated demonstration data, not real student exam results. Adding data through the administrator interface can increase these counts.

## Core tables and relationships

| Table | What it stores |
|---|---|
| `users` | Student number, name, and registration time |
| `sessions` | Quiz title, status, start time, and end time |
| `questions` | Question text |
| `question_options` | A–D options and which option is correct |
| `session_questions` | Questions assigned to each session and their order |
| `answers` | Sample answers linked to a student, session, question, and selected option |

An **ID** identifies a record. A **primary key** makes that ID unique. A **foreign key** links a record to another table.

For example, `answers.user_id` points to a student in `users`. The session-question link makes sure the answered question belongs to that session. The question-option link makes sure the selected option belongs to that question.

The database prevents duplicate student numbers, duplicate question assignments, duplicate positions within a session, and duplicate sample answers from the same student to the same question in the same session. A question cannot have more than one correct option. The seed script and tests check that every question has exactly four options and one correct option.

`PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, and `CHECK` rules protect the data. Indexes help the session reports and relationship lookups.

Every database connection that writes data must enable foreign key checks:

```sql
PRAGMA foreign_keys = ON;
```

## Session status

The core `sessions` table has three status values:

| Status | Meaning | Required times |
|---|---|---|
| `not_started` | Not started | Start and end are NULL |
| `ongoing` | In progress | Start exists; end is NULL |
| `finished` | Finished | Both exist; end is not before start |

A database CHECK rule enforces these combinations. The sample data includes all three statuses.

For web quizzes, the administrator's published opening and closing dates decide when a student can start. These dates are stored in `quiz_schedule`. Changing them does not change the historical status in `sessions`.

## Web tables

The application creates these tables from `app_schema.sql` when it starts:

| Table | What it stores |
|---|---|
| `app_settings` | Administrator password hash |
| `quiz_schedule` | Opening date, closing date, duration, and publication |
| `quiz_attempts` | A student's quiz start, fixed deadline, and submission time |
| `quiz_attempt_items` | The questions and options captured when an attempt starts |
| `quiz_responses` | The options selected through the web interface |

The web tables use the existing students, sessions, and questions. Each student has one web attempt per session. An answer must belong to a question in that attempt, and its option must belong to that question.

**Both answer groups are in `quiz.db`:**

- `answers` contains the 1,688 original sample answers.
- `quiz_responses` contains answers from quizzes taken through the interface.

Web answers do not overwrite sample answers. Date/time columns use readable text such as `2026-10-06 15:14:01`. Web dates use Istanbul time (UTC+3). Original sample dates and SQLite registration-time defaults retain their existing values.

## Scoring

| Answer | Points |
|---|---:|
| Correct | 1 |
| Incorrect | 0 |
| Blank or unanswered | 0 |

A selected option is stored by its numeric ID. Its A–D label is in `question_options`.

`selected_option_id = NULL` means a blank answer record. A question with no answer record is unanswered. In the web interface, clearing a selection saves NULL; a question never selected has no response row. Web result queries count both as blank by comparing responses with all questions in the attempt.

Scores are calculated from answers. Rankings are calculated by SQL queries; they are not separate stored tables. Higher total scores appear first.

## Which query file should I use?

SQL reports read the database and show results. Open `quiz.db` in DB Browser for SQLite, select **Execute SQL**, paste one report, and run it.

### `queries.sql`: sample data

| Query | What it shows |
|---|---|
| 1.1 | Record counts in the six core tables |
| 1.2 | Number of questions in each session |
| 1.3 | Number of distinct questions assigned to sessions |
| 1.4 | Questions that do not have four options and one correct option; expected result: no rows |
| 2.1 | Session status, participants, recorded answers, and progress percentage |
| 2.2 | Student progress in ongoing sample sessions |
| 2.3 | Answer counts for each question in ongoing sample sessions |
| 3.1 | Each student's correct, incorrect, blank, unanswered counts, score, and session rank |
| 3.2 | Session participant count, average, highest, and lowest score |
| 4 | Top 10 students by total sample score |

Core progress measures recorded answer rows, including explicit blank answers. Session results distinguish these blanks from questions without a record.

### `web_queries.sql`: real web quizzes

1. Student attempts, dates, answered-question counts, and correct-answer counts.
2. Completed quiz results, ordered by score within each session.
3. Top 10 students by total web score.

Use this file to see the results of quizzes you solve in the interface. It does not read the sample `answers` table.

The application does not automatically run this report file. It runs its own SQL inside `app.py` to display its pages.

## Queries to check the required counts

```sql
SELECT 'users' AS table_name, COUNT(*) AS record_count FROM users
UNION ALL
SELECT 'sessions', COUNT(*) FROM sessions
UNION ALL
SELECT 'questions', COUNT(*) FROM questions
UNION ALL
SELECT 'question_options', COUNT(*) FROM question_options
UNION ALL
SELECT 'session_questions', COUNT(*) FROM session_questions
UNION ALL
SELECT 'answers', COUNT(*) FROM answers;
```

Check that at least 100 distinct questions are assigned to sessions:

```sql
SELECT COUNT(DISTINCT question_id) AS distinct_assigned_questions
FROM session_questions;
```

Check the question count per session:

```sql
SELECT s.session_id, s.title, COUNT(sq.question_id) AS question_count
FROM sessions s
LEFT JOIN session_questions sq USING (session_id)
GROUP BY s.session_id, s.title
ORDER BY s.session_id;
```

Check that every question has four options and one correct option. A valid dataset returns no rows:

```sql
SELECT q.question_id,
       COUNT(o.option_id) AS option_count,
       SUM(o.is_correct) AS correct_option_count
FROM questions q
LEFT JOIN question_options o USING (question_id)
GROUP BY q.question_id
HAVING COUNT(o.option_id) <> 4 OR SUM(o.is_correct) <> 1;
```

## Using the interface

The administrator can view/add students and questions, create sessions, assign questions, and publish a schedule. The question list becomes locked after a web attempt starts. Questions referenced by historical answers are protected from removal from their original session.

Students choose an open session and answer its questions. Answers save when selected. Students can clear an answer, move between questions, and submit with **Finish quiz**.

The deadline is the earlier of **start time + duration** and **session closing time**. Reloading does not restart the timer. Schedule changes apply only to new attempts. A student who has already finished cannot take the same session again. There is no reset button in this version.

The server rejects late answers. Expired attempts are marked completed at their deadline on the next server request. Results show correct, incorrect, and blank counts.

This application runs locally. Students use student-number login; administrators use a password.

## Tests

```bash
python test_project.py
python test_app.py
```

The latest verified runs passed **28 database checks** and **13 web tests**.

The database checks run the ten core reports and nine invalid-operation tests. The invalid operations include nonexistent users/questions, questions outside a session, duplicate answers, options from another question, invalid status/time combinations, duplicate assignments, and a second correct option. These operations are expected to fail. The test runner uses rollback to preserve the data.

The web tests use temporary databases and check access, scheduling, time limits, saving, scoring, data preservation, and readable-date migrations.

These checks should return no foreign key errors and `ok` for database integrity:

```sql
PRAGMA foreign_key_check;
PRAGMA integrity_check;
```
