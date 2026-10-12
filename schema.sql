PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_number TEXT NOT NULL UNIQUE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (
        status IN ('not_started', 'ongoing', 'finished')
    ),
    start_time TEXT,
    end_time TEXT,

    -- Durum ile zaman damgalarının tutarlılığı
    CHECK (
        (status = 'not_started'
            AND start_time IS NULL
            AND end_time IS NULL)
     OR (status = 'ongoing'
            AND start_time IS NOT NULL
            AND end_time IS NULL)
     OR (status = 'finished'
            AND start_time IS NOT NULL
            AND end_time IS NOT NULL
            AND end_time >= start_time)
    )
);

CREATE TABLE IF NOT EXISTS questions (
    question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS question_options (
    option_id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    option_label TEXT NOT NULL CHECK (
        option_label IN ('A', 'B', 'C', 'D')
    ),
    option_text TEXT NOT NULL,
    is_correct INTEGER NOT NULL CHECK (
        is_correct IN (0, 1)
    ),

    FOREIGN KEY (question_id)
        REFERENCES questions(question_id),

    UNIQUE (question_id, option_label),
    UNIQUE (question_id, option_id)
);

CREATE TABLE IF NOT EXISTS session_questions (
    session_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    question_order INTEGER NOT NULL CHECK (
        question_order > 0
    ),

    PRIMARY KEY (session_id, question_id),

    FOREIGN KEY (session_id)
        REFERENCES sessions(session_id),

    FOREIGN KEY (question_id)
        REFERENCES questions(question_id),

    UNIQUE (session_id, question_order)
);

CREATE TABLE IF NOT EXISTS answers (
    answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    session_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    selected_option_id INTEGER,  -- NULL = boş cevap
    answered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    -- Soru gerçekten bu oturumda yer almalı
    FOREIGN KEY (session_id, question_id)
        REFERENCES session_questions(session_id, question_id),

    -- Seçilen şık bu soruya ait olmalı (NULL ise denetlenmez)
    FOREIGN KEY (question_id, selected_option_id)
        REFERENCES question_options(question_id, option_id),

    -- Bir kullanıcı bir oturumdaki soruyu bir kez cevaplar
    UNIQUE (user_id, session_id, question_id)
);

-- Soru başına en fazla bir doğru şık
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_correct_option_per_question
ON question_options(question_id)
WHERE is_correct = 1;

-- Bileşik yabancı anahtar (session_id, question_id) ve oturum bazlı sorgular
CREATE INDEX IF NOT EXISTS idx_answers_session_question
ON answers(session_id, question_id);

-- Bir sorunun hangi oturumlarda olduğunu bulmak için
CREATE INDEX IF NOT EXISTS idx_session_questions_question
ON session_questions(question_id);