PRAGMA foreign_keys = ON;

-- ==================================================
-- INTEGRITY TESTS
-- Every statement below is EXPECTED TO FAIL.
-- The tests do not use hard-coded IDs, so they work
-- even if AUTOINCREMENT values differ between builds.
--
-- Run each statement separately. Most SQL tools stop
-- at the first error when the whole file is executed.
-- If a statement is accepted by mistake, it changes
-- the data: rebuild the database with seed.py.
-- ==================================================


-- ==================================================
-- TEST 1: Answer for a user that does not exist
-- Expected: FOREIGN KEY constraint failed
-- ==================================================

INSERT INTO answers (
    user_id, session_id, question_id, selected_option_id
)
SELECT
    999999, session_id, question_id, selected_option_id
FROM answers
WHERE selected_option_id IS NOT NULL
LIMIT 1;


-- ==================================================
-- TEST 2: Answer for a question that does not exist
-- Expected: FOREIGN KEY constraint failed
-- ==================================================

INSERT INTO answers (
    user_id, session_id, question_id, selected_option_id
)
SELECT
    user_id, session_id, 999999, NULL
FROM answers
LIMIT 1;


-- ==================================================
-- TEST 3: Question exists, but is not part of the session
-- Expected: FOREIGN KEY constraint failed
-- ==================================================

INSERT INTO answers (
    user_id, session_id, question_id, selected_option_id
)
SELECT
    (SELECT MIN(user_id) FROM users),
    s.session_id,
    q.question_id,
    NULL
FROM sessions s
CROSS JOIN questions q
WHERE NOT EXISTS (
    SELECT 1
    FROM session_questions sq
    WHERE sq.session_id = s.session_id
      AND sq.question_id = q.question_id
)
LIMIT 1;


-- ==================================================
-- TEST 4: Duplicate answer
-- Same user, same session, same question.
-- Expected: UNIQUE constraint failed
-- ==================================================

INSERT INTO answers (
    user_id, session_id, question_id, selected_option_id, answered_at
)
SELECT
    user_id, session_id, question_id, selected_option_id, answered_at
FROM answers
LIMIT 1;


-- ==================================================
-- TEST 5: Selected option belongs to another question
-- The user has not answered this question yet,
-- so the only rule that can reject it is the
-- (question_id, selected_option_id) foreign key.
-- Expected: FOREIGN KEY constraint failed
-- ==================================================

INSERT INTO answers (
    user_id, session_id, question_id, selected_option_id
)
SELECT
    u.user_id,
    sq.session_id,
    sq.question_id,
    (SELECT o.option_id
     FROM question_options o
     WHERE o.question_id <> sq.question_id
     LIMIT 1)
FROM users u
CROSS JOIN session_questions sq
WHERE NOT EXISTS (
    SELECT 1
    FROM answers a
    WHERE a.user_id = u.user_id
      AND a.session_id = sq.session_id
      AND a.question_id = sq.question_id
)
LIMIT 1;


-- ==================================================
-- TEST 6: Invalid session status
-- Expected: CHECK constraint failed
-- ==================================================

INSERT INTO sessions (title, status, start_time, end_time)
VALUES ('Invalid Status Test', 'paused', NULL, NULL);


-- ==================================================
-- TEST 7: Finished session without an end time
-- Status and timestamps must be consistent.
-- Expected: CHECK constraint failed
-- ==================================================

INSERT INTO sessions (title, status, start_time, end_time)
VALUES ('Inconsistent Time Test', 'finished', '2026-10-01 10:00:00', NULL);


-- ==================================================
-- TEST 8: Same question added to the same session twice
-- Expected: UNIQUE constraint failed
-- ==================================================

INSERT INTO session_questions (session_id, question_id, question_order)
SELECT session_id, question_id, 999
FROM session_questions
LIMIT 1;


-- ==================================================
-- TEST 9: A question gets a second correct option
-- Expected: UNIQUE constraint failed
-- ==================================================

UPDATE question_options
SET is_correct = 1
WHERE option_id = (
    SELECT option_id
    FROM question_options
    WHERE is_correct = 0
    ORDER BY option_id
    LIMIT 1
);