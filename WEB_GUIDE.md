# Quiz Campus — User Guide

## Starting the application

This is a local Python and Flask web application. In PyCharm, select the project's Python interpreter. Install the dependencies and start the server:

```bash
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5050** in your browser. You can also right-click `app.py` in PyCharm and select **Run 'app'**. Keep the server running while using the interface. Stop it with Ctrl+C in the terminal or the Stop button in PyCharm.

If the port is already occupied, stop the other instance or choose another port:

```bash
PORT=5052 python app.py
```

If `quiz.db` does not exist, run `python seed.py` first. The seed script preserves an existing populated database.

## Administrator

1. Open **http://127.0.0.1:5050/admin/login**.
2. On a fresh installation, choose an administrator password of at least eight characters and confirm it. Initial setup is available only from the computer running the server. There is no default administrator password. If the database already has an administrator account, sign in with its existing password.
3. Use **Overview** to see sessions, user/question counts, and real exam participation and results.
4. Click **Edit** beside a session. Enter its opening and closing dates and its duration in minutes. Select **Publish to students**, then click **Save schedule**. Dates use **Europe/Istanbul (UTC+3)**.
5. Assign questions on the same page. The question list is locked after the first web attempt starts. Questions with historical sample answers cannot be removed from their original session; create another session for a different set of questions.
6. Use **Users** to browse/search students or add a student number, first name, and last name.
7. Use **Question bank** to inspect questions, options, and correct answers. Add new questions with four options and exactly one correct answer, then assign them to a session.
8. Use **Create a new session** to add a title, assign questions, and configure a schedule.
9. Use the password settings page to change the administrator password by entering the current password and a new one.

On a fresh web installation, the five sample sessions are unpublished until configured. Their historical sample dates do not automatically open them to students.

Unpublishing prevents new attempts. Changing a schedule or duration applies to new attempts only; it does not extend the deadline of an attempt already in progress. Extending the closing time does not grant a second attempt to a student who has already finished. This version has no administrator reset button.

## Student

- Sign in with a registered student number, for example `20260003`. Administrators can add more students.
- View all sessions and their schedules. Start a quiz only within its published opening/closing window. Entry closes exactly at the closing time.
- Each student has one web attempt per session. Returning to an unfinished attempt resumes it; refreshing or closing the page does not grant another attempt.
- The deadline is the earlier of **start time + quiz duration** and **session closing time**. A late entrant receives only the time remaining before closing.
- Answers save when an option is selected. Move with **Previous**, **Next**, or the question navigator. Use **Clear answer / leave blank** to remove a selection.
- Click **Finish quiz** to submit early. The result shows correct, incorrect, and blank counts. Correct answers earn one point; incorrect and blank answers earn zero.
- The server enforces the deadline even if the browser tab is closed or its countdown stops. Expired attempts are marked completed at their deadline on the next server request. Late answers are rejected.
- Connection problems show a warning. Unsaved answers are retried while the tab remains open; closing the page can lose answers that never reached the server.

## Database and additional tables

Before the first web schema migration, the application creates a one-time `quiz.before_ui.db` backup. The original six tables and 1,688 sample answers are preserved. The additional tables are defined in `app_schema.sql` and created automatically when the application starts.

| Table | Purpose |
|---|---|
| `app_settings` | Administrator password hash; the plain password is not stored |
| `quiz_schedule` | Session opening/closing dates, duration, and publication |
| `quiz_attempts` | One attempt per student/session, start, fixed deadline, and completion |
| `quiz_attempt_items` | Snapshot of each attempt's questions and options |
| `quiz_responses` | Answers saved through the web interface |

Web date/time columns store readable Istanbul timestamps in `YYYY-MM-DD HH:MM:SS` format. A `NULL` submission time means the attempt is still in progress. A response with `selected_option_id = NULL` is an explicitly cleared answer. A question with no response row is unanswered; both count as blank in web results and score zero.

**Sample and real web answers are separate.** `answers` contains the sample dataset; `quiz_responses` contains web answers. Both are in the active `quiz.db`. Web attempts do not overwrite sample answers.

- Run individual reports from `queries.sql` for sample counts, progress, results, and rankings.
- Run individual reports from `web_queries.sql` for real web progress, results, and the top 10 students by total score.
- In DB Browser for SQLite, use **Browse Data** to inspect tables and **Execute SQL** to run a report. The application does not automatically execute `web_queries.sql`; its screens use SQL inside `app.py`.

`.quiz-secret` is generated locally on first startup to sign browser login sessions. It is not the administrator password. Exclude it from submission archives. Deleting it invalidates existing browser sessions without deleting quiz records.

## Tests

```bash
python test_app.py
python test_project.py
```

`test_app.py` runs 13 integration tests against temporary databases. It checks schedules, deadlines, refresh/resume, options, access permissions, adding users/questions, preservation of sample data, scoring, and timestamp migrations. It does not add test students or attempts to the active database.

`test_project.py` checks minimum record counts, question structure, the ten core reports, nine intentionally invalid operations, and database integrity. Invalid-operation tests use rollback to preserve the final data.

## Submission and local use

Include the source files, `quiz.db`, SQL reports, README, diagrams, `requirements.txt`, and the complete `static` and `templates` folders. The recipient installs dependencies on their own computer; `.venv`, `.idea`, `__pycache__`, `.quiz-secret`, and backup databases are not required.

This version is intended for local use and assignment demonstration. Student-number login allows someone who knows a number to sign in as that student. Public deployment would require hosting, HTTPS, and stronger student authentication.
