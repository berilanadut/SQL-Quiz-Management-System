-- Additional tables for the web UI; the original six tables remain intact.
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_schedule (
    session_id INTEGER PRIMARY KEY REFERENCES sessions(session_id),
    opens_at TEXT NOT NULL,
    closes_at TEXT NOT NULL CHECK(closes_at > opens_at),
    duration_minutes INTEGER NOT NULL CHECK(duration_minutes BETWEEN 1 AND 600),
    published INTEGER NOT NULL DEFAULT 0 CHECK(published IN (0,1))
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id),
    session_id INTEGER NOT NULL REFERENCES sessions(session_id),
    started_at TEXT NOT NULL,
    deadline TEXT NOT NULL CHECK(deadline > started_at),
    submitted_at TEXT,
    UNIQUE(user_id, session_id)
);
CREATE INDEX IF NOT EXISTS idx_quiz_attempt_session ON quiz_attempts(session_id, submitted_at);
CREATE TABLE IF NOT EXISTS quiz_attempt_items (
    attempt_id INTEGER NOT NULL REFERENCES quiz_attempts(attempt_id),
    question_id INTEGER NOT NULL REFERENCES questions(question_id),
    position INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    options_json TEXT NOT NULL,
    correct_option_id INTEGER NOT NULL,
    PRIMARY KEY(attempt_id, question_id),
    UNIQUE(attempt_id, position),
    FOREIGN KEY(question_id, correct_option_id) REFERENCES question_options(question_id, option_id)
);
CREATE TABLE IF NOT EXISTS quiz_responses (
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    selected_option_id INTEGER,
    answered_at TEXT NOT NULL,
    PRIMARY KEY(attempt_id, question_id),
    FOREIGN KEY(attempt_id, question_id) REFERENCES quiz_attempt_items(attempt_id, question_id),
    FOREIGN KEY(question_id, selected_option_id) REFERENCES question_options(question_id, option_id)
);
