PRAGMA foreign_keys = ON;

-- ==================================================
-- SCORING RULE
-- Correct answer : +1 point
-- Wrong answer   :  0 point
-- Blank answer   :  0 point
-- ==================================================


-- ==================================================
-- 1) VERIFY DATABASE COUNTS
-- ==================================================

-- 1.1 Record counts
SELECT 'users' AS table_name, COUNT(*) AS record_count
FROM users

UNION ALL

SELECT 'sessions', COUNT(*)
FROM sessions

UNION ALL

SELECT 'questions', COUNT(*)
FROM questions

UNION ALL

SELECT 'question_options', COUNT(*)
FROM question_options

UNION ALL

SELECT 'session_questions', COUNT(*)
FROM session_questions

UNION ALL

SELECT 'answers', COUNT(*)
FROM answers;


-- 1.2 Number of questions in each session
SELECT
    s.session_id,
    s.title,
    COUNT(sq.question_id) AS question_count
FROM sessions s
LEFT JOIN session_questions sq
    ON sq.session_id = s.session_id
GROUP BY
    s.session_id,
    s.title
ORDER BY
    s.session_id;


-- 1.3 Total number of distinct questions used in sessions
SELECT
    COUNT(DISTINCT question_id) AS distinct_question_count
FROM session_questions;


-- 1.4 Every question must have exactly 4 options
-- and exactly 1 correct option.
-- Expected result: 0 rows

SELECT
    q.question_id,
    COUNT(o.option_id) AS option_count,
    SUM(o.is_correct) AS correct_option_count
FROM questions q
LEFT JOIN question_options o
    ON o.question_id = q.question_id
GROUP BY
    q.question_id
HAVING
       COUNT(o.option_id) <> 4
    OR SUM(o.is_correct) <> 1;



-- ==================================================
-- 2) SESSION STATUS AND PROGRESS
-- ==================================================

-- 2.1 General progress of all sessions

WITH question_counts AS (
    SELECT
        session_id,
        COUNT(*) AS total_questions
    FROM session_questions
    GROUP BY session_id
),

answer_summary AS (
    SELECT
        session_id,
        COUNT(DISTINCT user_id) AS active_participants,
        COUNT(*) AS answer_records
    FROM answers
    GROUP BY session_id
)

SELECT
    s.session_id,
    s.title,
    s.status,
    s.start_time,
    s.end_time,

    qc.total_questions,

    COALESCE(
        a.active_participants,
        0
    ) AS active_participants,

    COALESCE(
        a.answer_records,
        0
    ) AS answer_records,

    ROUND(
        100.0
        * COALESCE(a.answer_records, 0)
        /
        NULLIF(
            COALESCE(a.active_participants, 0)
            * qc.total_questions,
            0
        ),
        1
    ) AS progress_percentage

FROM sessions s

JOIN question_counts qc
    ON qc.session_id = s.session_id

LEFT JOIN answer_summary a
    ON a.session_id = s.session_id

ORDER BY
    s.session_id;


-- 2.2 User-based live progress for ongoing sessions

SELECT
    s.session_id,
    s.title,

    u.student_number,

    u.first_name || ' ' || u.last_name
        AS full_name,

    COUNT(a.answer_id)
        AS answered_questions,

    (
        SELECT COUNT(*)
        FROM session_questions sq
        WHERE sq.session_id = s.session_id
    ) AS total_questions,

    ROUND(
        100.0
        * COUNT(a.answer_id)
        /
        (
            SELECT COUNT(*)
            FROM session_questions sq
            WHERE sq.session_id = s.session_id
        ),
        1
    ) AS progress_percentage,

    MAX(a.answered_at)
        AS last_answer_time

FROM sessions s

JOIN answers a
    ON a.session_id = s.session_id

JOIN users u
    ON u.user_id = a.user_id

WHERE
    s.status = 'ongoing'

GROUP BY
    s.session_id,
    s.title,
    u.user_id,
    u.student_number,
    u.first_name,
    u.last_name

ORDER BY
    answered_questions DESC,
    u.student_number;


-- 2.3 Question-based live status for ongoing sessions

SELECT
    s.session_id,

    sq.question_order
        AS question_order,

    q.question_text,

    COUNT(a.answer_id)
        AS answer_count

FROM sessions s

JOIN session_questions sq
    ON sq.session_id = s.session_id

JOIN questions q
    ON q.question_id = sq.question_id

LEFT JOIN answers a
    ON  a.session_id = sq.session_id
    AND a.question_id = sq.question_id

WHERE
    s.status = 'ongoing'

GROUP BY
    s.session_id,
    sq.question_id,
    sq.question_order,
    q.question_text

ORDER BY
    s.session_id,
    sq.question_order;



-- ==================================================
-- 3) SESSION RESULTS
-- ==================================================

-- 3.1 Results for each user in each session

WITH evaluation AS (

    SELECT
        a.user_id,
        a.session_id,
        a.question_id,

        CASE

            WHEN a.selected_option_id IS NULL
                THEN 'blank'

            WHEN o.is_correct = 1
                THEN 'correct'

            ELSE
                'wrong'

        END AS result

    FROM answers a

    LEFT JOIN question_options o
        ON o.option_id = a.selected_option_id
),

scores AS (

    SELECT
        e.user_id,
        e.session_id,

        SUM(
            CASE
                WHEN e.result = 'correct'
                THEN 1
                ELSE 0
            END
        ) AS correct_count,

        SUM(
            CASE
                WHEN e.result = 'wrong'
                THEN 1
                ELSE 0
            END
        ) AS wrong_count,

        SUM(
            CASE
                WHEN e.result = 'blank'
                THEN 1
                ELSE 0
            END
        ) AS blank_count,

        COUNT(*)
            AS answer_records

    FROM evaluation e

    GROUP BY
        e.user_id,
        e.session_id
)

SELECT
    s.session_id,
    s.title,
    s.status,

    RANK() OVER (
        PARTITION BY sc.session_id
        ORDER BY sc.correct_count DESC
    ) AS rank_in_session,

    u.student_number,

    u.first_name || ' ' || u.last_name
        AS full_name,

    sc.correct_count,
    sc.wrong_count,
    sc.blank_count,

    sc.answer_records,

    (
        SELECT COUNT(*)
        FROM session_questions sq
        WHERE sq.session_id = sc.session_id
    ) - sc.answer_records
        AS unanswered_count,

    sc.correct_count
        AS score

FROM scores sc

JOIN users u
    ON u.user_id = sc.user_id

JOIN sessions s
    ON s.session_id = sc.session_id

ORDER BY
    sc.session_id,
    rank_in_session,
    u.student_number;


-- 3.2 Session summary

WITH user_scores AS (

    SELECT
        a.session_id,
        a.user_id,

        SUM(
            CASE
                WHEN o.is_correct = 1
                THEN 1
                ELSE 0
            END
        ) AS score

    FROM answers a

    LEFT JOIN question_options o
        ON o.option_id = a.selected_option_id

    GROUP BY
        a.session_id,
        a.user_id
)

SELECT
    s.session_id,
    s.title,
    s.status,

    COUNT(us.user_id)
        AS participant_count,

    ROUND(
        AVG(us.score),
        2
    ) AS average_score,

    MAX(us.score)
        AS highest_score,

    MIN(us.score)
        AS lowest_score

FROM user_scores us

JOIN sessions s
    ON s.session_id = us.session_id

GROUP BY
    s.session_id,
    s.title,
    s.status

ORDER BY
    s.session_id;



-- ==================================================
-- 4) TOP USERS ACROSS ALL SESSIONS
-- ==================================================

SELECT
    RANK() OVER (
        ORDER BY
            SUM(
                CASE
                    WHEN o.is_correct = 1
                    THEN 1
                    ELSE 0
                END
            ) DESC
    ) AS overall_rank,

    u.student_number,

    u.first_name || ' ' || u.last_name
        AS full_name,

    COUNT(
        DISTINCT a.session_id
    ) AS sessions_joined,

    COUNT(*)
        AS answer_records,

    SUM(
        CASE
            WHEN o.is_correct = 1
            THEN 1
            ELSE 0
        END
    ) AS total_score,

    ROUND(
        100.0
        *
        SUM(
            CASE
                WHEN o.is_correct = 1
                THEN 1
                ELSE 0
            END
        )
        /
        COUNT(*),
        1
    ) AS accuracy_percentage

FROM answers a

JOIN users u
    ON u.user_id = a.user_id

LEFT JOIN question_options o
    ON o.option_id = a.selected_option_id

GROUP BY
    a.user_id,
    u.student_number,
    u.first_name,
    u.last_name

ORDER BY
    total_score DESC,
    u.student_number

LIMIT 10;