PRAGMA foreign_keys = ON;

-- Live and completed attempts made through the web UI.
SELECT s.title, u.student_number, u.first_name || ' ' || u.last_name AS full_name,
       a.started_at, a.deadline, a.submitted_at,
       COUNT(i.question_id) AS total_questions,
       SUM(r.selected_option_id IS NOT NULL) AS answered_questions,
       COALESCE(SUM(r.selected_option_id = i.correct_option_id), 0) AS correct_count
FROM quiz_attempts a
JOIN users u USING(user_id)
JOIN sessions s USING(session_id)
JOIN quiz_attempt_items i USING(attempt_id)
LEFT JOIN quiz_responses r USING(attempt_id, question_id)
GROUP BY a.attempt_id
ORDER BY a.started_at DESC;

-- Results of completed real exams, including elapsed exams not yet visited.
SELECT s.title, u.student_number,
       COUNT(*) AS total_questions,
       COALESCE(SUM(r.selected_option_id = i.correct_option_id), 0) AS score,
       COALESCE(SUM(r.selected_option_id IS NOT NULL AND r.selected_option_id <> i.correct_option_id), 0) AS wrong_count,
       SUM(r.selected_option_id IS NULL) AS blank_count
FROM quiz_attempts a
JOIN sessions s USING(session_id)
JOIN users u USING(user_id)
JOIN quiz_attempt_items i USING(attempt_id)
LEFT JOIN quiz_responses r USING(attempt_id, question_id)
WHERE a.submitted_at IS NOT NULL OR a.deadline <= datetime('now', '+3 hours')
GROUP BY a.attempt_id
ORDER BY s.session_id, score DESC;

-- Overall ranking for the web UI; the original sample answers are excluded.
SELECT u.student_number, u.first_name || ' ' || u.last_name AS full_name,
       COUNT(DISTINCT a.attempt_id) AS completed_exams,
       COALESCE(SUM(r.selected_option_id = i.correct_option_id), 0) AS total_score
FROM quiz_attempts a
JOIN users u USING(user_id)
JOIN quiz_attempt_items i USING(attempt_id)
LEFT JOIN quiz_responses r USING(attempt_id, question_id)
WHERE a.submitted_at IS NOT NULL OR a.deadline <= datetime('now', '+3 hours')
GROUP BY a.user_id
ORDER BY total_score DESC, u.student_number
LIMIT 10;
