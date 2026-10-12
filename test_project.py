import sqlite3
from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "quiz.db"
QUERIES_PATH = BASE_DIR / "queries.sql"
INTEGRITY_PATH = BASE_DIR / "integrity_tests.sql"
RESULT_FILE = BASE_DIR / "TEST_RESULTS.txt"

results = []


def add_result(test_name, passed, message):
    status = "PASS" if passed else "FAIL"
    line = f"{status} - {test_name}: {message}"

    results.append(line)
    print(line)


def split_sql_statements(sql_text):
    """
    Splits a SQL file into complete SQL statements.
    Comments and multiline statements are supported.
    """

    statements = []
    current_statement = ""

    for line in sql_text.splitlines():
        current_statement += line + "\n"

        if sqlite3.complete_statement(current_statement):
            statement = current_statement.strip()

            if statement:
                statements.append(statement)

            current_statement = ""

    if current_statement.strip():
        statements.append(current_statement.strip())

    return statements


# ==================================================
# DATABASE CONNECTION
# ==================================================

conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=rw", uri=True)
conn.execute("PRAGMA foreign_keys = ON;")

cursor = conn.cursor()


# ==================================================
# 1) BASIC DATABASE CHECKS
# ==================================================

basic_checks = {
    "Users count":
        ("SELECT COUNT(*) FROM users;", 50),

    "Sessions count":
        ("SELECT COUNT(*) FROM sessions;", 5),

    "Questions count":
        ("SELECT COUNT(*) FROM questions;", 100),

    "Question options count":
        ("SELECT COUNT(*) FROM question_options;", 400),

    "Session questions count":
        ("SELECT COUNT(*) FROM session_questions;", 100),
}


for test_name, (query, expected) in basic_checks.items():

    actual = cursor.execute(query).fetchone()[0]

    add_result(
        test_name,
        actual >= expected,
        f"minimum={expected}, actual={actual}"
    )


# ==================================================
# 2) ANSWER COUNT
# ==================================================

answer_count = cursor.execute(
    "SELECT COUNT(*) FROM answers;"
).fetchone()[0]

add_result(
    "Answers exist",
    answer_count > 0,
    f"actual={answer_count}"
)


# ==================================================
# 3) QUESTION STRUCTURE
#
# Every question must have:
# - exactly 4 options
# - exactly 1 correct option
# ==================================================

invalid_questions = cursor.execute("""
    SELECT
        q.question_id
    FROM questions q

    LEFT JOIN question_options o
        ON o.question_id = q.question_id

    GROUP BY
        q.question_id

    HAVING
           COUNT(o.option_id) <> 4
        OR SUM(o.is_correct) <> 1;
""").fetchall()


add_result(
    "Question option structure",
    len(invalid_questions) == 0,
    f"invalid_questions={len(invalid_questions)}"
)


# ==================================================
# 4) RUN EVERY QUERY IN queries.sql
# ==================================================

queries_text = QUERIES_PATH.read_text(
    encoding="utf-8"
)

query_statements = split_sql_statements(
    queries_text
)

query_number = 0


for statement in query_statements:

    # PRAGMA is configuration, not a report query.
    if statement.lstrip().upper().startswith("PRAGMA"):
        cursor.execute(statement)
        continue

    query_number += 1

    try:
        cursor.execute(statement)

        # Fetch results if this statement returns rows.
        if cursor.description is not None:
            rows = cursor.fetchall()
            row_count = len(rows)
        else:
            row_count = 0

        add_result(
            f"queries.sql query {query_number}",
            True,
            f"executed successfully, rows={row_count}"
        )

    except sqlite3.Error as error:

        add_result(
            f"queries.sql query {query_number}",
            False,
            str(error)
        )


# ==================================================
# 5) RUN EVERY INTEGRITY TEST
#
# Every INSERT / UPDATE in integrity_tests.sql
# is EXPECTED TO FAIL.
# ==================================================

integrity_text = INTEGRITY_PATH.read_text(
    encoding="utf-8"
)

integrity_statements = split_sql_statements(
    integrity_text
)

integrity_number = 0


for statement in integrity_statements:

    # Enable FK but do not treat PRAGMA as an expected failure.
    if statement.lstrip().upper().startswith("PRAGMA"):
        cursor.execute(statement)
        continue

    integrity_number += 1

    cursor.execute(
        "SAVEPOINT integrity_test;"
    )

    try:

        cursor.execute(statement)

        # If invalid SQL was accepted, undo the change.
        cursor.execute(
            "ROLLBACK TO integrity_test;"
        )

        cursor.execute(
            "RELEASE integrity_test;"
        )

        add_result(
            f"Integrity test {integrity_number}",
            False,
            "invalid operation was accepted"
        )

    except sqlite3.IntegrityError as error:

        cursor.execute(
            "ROLLBACK TO integrity_test;"
        )

        cursor.execute(
            "RELEASE integrity_test;"
        )

        add_result(
            f"Integrity test {integrity_number}",
            True,
            str(error)
        )

    except sqlite3.Error as error:

        cursor.execute(
            "ROLLBACK TO integrity_test;"
        )

        cursor.execute(
            "RELEASE integrity_test;"
        )

        add_result(
            f"Integrity test {integrity_number}",
            False,
            f"unexpected SQLite error: {error}"
        )


# ==================================================
# 6) FOREIGN KEY CHECK
# ==================================================

foreign_key_errors = cursor.execute(
    "PRAGMA foreign_key_check;"
).fetchall()


add_result(
    "Foreign key check",
    len(foreign_key_errors) == 0,
    f"errors={len(foreign_key_errors)}"
)


# ==================================================
# 7) DATABASE INTEGRITY CHECK
# ==================================================

integrity_result = cursor.execute(
    "PRAGMA integrity_check;"
).fetchone()[0]


add_result(
    "SQLite integrity check",
    integrity_result == "ok",
    integrity_result
)


# ==================================================
# TEST SUMMARY
# ==================================================

passed_count = sum(
    1
    for result in results
    if result.startswith("PASS")
)

failed_count = sum(
    1
    for result in results
    if result.startswith("FAIL")
)


summary = [
    "",
    "==================================================",
    "SQL QUIZ PROJECT - AUTOMATIC TEST RESULTS",
    "==================================================",
    f"Test time: {datetime.now():%Y-%m-%d %H:%M:%S}",
    f"Database: {DB_PATH.name}",
    f"queries.sql statements tested: {query_number}",
    f"integrity_tests.sql statements tested: {integrity_number}",
    f"Passed: {passed_count}",
    f"Failed: {failed_count}",
    f"Total: {len(results)}",
    "==================================================",
    ""
]


output = "\n".join(
    summary + results
)


RESULT_FILE.write_text(
    output,
    encoding="utf-8"
)


print()
print(
    f"Test results saved to: {RESULT_FILE.name}"
)

print(
    f"Passed: {passed_count} | "
    f"Failed: {failed_count}"
)


conn.close()
raise SystemExit(1 if failed_count else 0)
