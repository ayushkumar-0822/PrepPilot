-- PrepPilot SQLite schema (created automatically by database/db_manager.py on first run)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name       TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    salt            TEXT NOT NULL,
    course          TEXT,
    semester        INTEGER,
    created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS user_settings (
    user_id             INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    daily_hours         REAL    NOT NULL DEFAULT 4,
    preferred_time      TEXT    NOT NULL DEFAULT 'Morning',
    session_minutes     INTEGER NOT NULL DEFAULT 50,
    break_minutes       INTEGER NOT NULL DEFAULT 10,
    rest_days           TEXT    NOT NULL DEFAULT '',      -- comma separated weekday numbers (0=Mon)
    day_overrides       TEXT    NOT NULL DEFAULT '{}',    -- JSON {"YYYY-MM-DD": hours}
    pomodoro_study_min  INTEGER NOT NULL DEFAULT 25,
    pomodoro_break_min  INTEGER NOT NULL DEFAULT 5
);

CREATE TABLE IF NOT EXISTS subjects (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name                TEXT    NOT NULL,
    exam_date           TEXT    NOT NULL,
    total_marks         INTEGER NOT NULL DEFAULT 100,
    exam_duration_min   INTEGER NOT NULL DEFAULT 180,
    priority            TEXT    NOT NULL DEFAULT 'Medium',   -- Low / Medium / High
    difficulty          TEXT    NOT NULL DEFAULT 'Medium',   -- Easy / Medium / Hard
    target_marks        INTEGER NOT NULL DEFAULT 60,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE(user_id, name)
);

CREATE TABLE IF NOT EXISTS chapters (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id          INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    name                TEXT    NOT NULL,
    est_hours           REAL    NOT NULL DEFAULT 5,
    difficulty          INTEGER NOT NULL DEFAULT 3 CHECK (difficulty BETWEEN 1 AND 5),
    completion_pct      REAL    NOT NULL DEFAULT 0 CHECK (completion_pct BETWEEN 0 AND 100),
    revision_status     TEXT    NOT NULL DEFAULT 'Not revised',  -- Not revised / In progress / Revised
    last_revised        TEXT,
    mock_accuracy       REAL,          -- 0-100, NULL when no mock history
    mock_attempts       INTEGER NOT NULL DEFAULT 0,
    UNIQUE(subject_id, name)
);

CREATE TABLE IF NOT EXISTS questions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject         TEXT    NOT NULL,
    chapter         TEXT    NOT NULL,
    question_text   TEXT    NOT NULL,
    option_a        TEXT    NOT NULL,
    option_b        TEXT    NOT NULL,
    option_c        TEXT    NOT NULL,
    option_d        TEXT    NOT NULL,
    correct_option  TEXT    NOT NULL CHECK (correct_option IN ('A','B','C','D')),
    explanation     TEXT    NOT NULL DEFAULT '',
    difficulty      TEXT    NOT NULL DEFAULT 'Medium' CHECK (difficulty IN ('Easy','Medium','Hard')),
    marks           REAL    NOT NULL DEFAULT 1,
    is_sample       INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS mock_tests (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    test_type           TEXT    NOT NULL,
    title               TEXT    NOT NULL,
    subject             TEXT,
    chapters            TEXT,
    difficulty          TEXT,
    num_questions       INTEGER NOT NULL,
    duration_min        INTEGER NOT NULL,
    negative_marking    INTEGER NOT NULL DEFAULT 0,
    negative_fraction   REAL    NOT NULL DEFAULT 0.25,
    started_at          TEXT    NOT NULL,
    deadline            TEXT    NOT NULL,          -- persistent deadline (ISO timestamp)
    submitted_at        TEXT,
    status              TEXT    NOT NULL DEFAULT 'in_progress',   -- in_progress / submitted
    auto_submitted      INTEGER NOT NULL DEFAULT 0,
    total_marks         REAL,
    marks_obtained      REAL,
    percentage          REAL,
    accuracy            REAL,
    correct_count       INTEGER,
    incorrect_count     INTEGER,
    unattempted_count   INTEGER,
    time_taken_sec      INTEGER
);

-- Each answer row also keeps a snapshot of the question, so editing or
-- deleting a question later never changes historical results.
CREATE TABLE IF NOT EXISTS mock_test_answers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    mock_test_id    INTEGER NOT NULL REFERENCES mock_tests(id) ON DELETE CASCADE,
    question_id     INTEGER REFERENCES questions(id) ON DELETE SET NULL,
    q_order         INTEGER NOT NULL,
    subject         TEXT    NOT NULL,
    chapter         TEXT    NOT NULL,
    question_text   TEXT    NOT NULL,
    option_a        TEXT    NOT NULL,
    option_b        TEXT    NOT NULL,
    option_c        TEXT    NOT NULL,
    option_d        TEXT    NOT NULL,
    correct_option  TEXT    NOT NULL,
    explanation     TEXT    NOT NULL DEFAULT '',
    marks           REAL    NOT NULL,
    selected_option TEXT,
    marked_review   INTEGER NOT NULL DEFAULT 0,
    is_correct      INTEGER,
    marks_awarded   REAL,
    UNIQUE(mock_test_id, q_order)
);

-- Actual study time (from the timer, completed planner sessions or manual logs)
CREATE TABLE IF NOT EXISTS study_sessions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id      INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    chapter_id      INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
    subject_name    TEXT,
    session_date    TEXT    NOT NULL,
    start_time      TEXT,
    duration_min    REAL    NOT NULL,
    source          TEXT    NOT NULL DEFAULT 'timer',     -- timer / planner / manual
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Planned timetable sessions
CREATE TABLE IF NOT EXISTS study_schedules (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id      INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    chapter_id      INTEGER REFERENCES chapters(id) ON DELETE CASCADE,
    session_date    TEXT    NOT NULL,
    start_time      TEXT    NOT NULL,
    end_time        TEXT    NOT NULL,
    duration_min    INTEGER NOT NULL,
    session_type    TEXT    NOT NULL DEFAULT 'study',     -- study / revision
    status          TEXT    NOT NULL DEFAULT 'pending',   -- pending / completed / missed / proposed
    priority_score  REAL,
    reason          TEXT,
    completed_at    TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS revision_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id     INTEGER REFERENCES questions(id) ON DELETE CASCADE,
    item_type       TEXT    NOT NULL,          -- incorrect / review / bookmark
    source_test_id  INTEGER REFERENCES mock_tests(id) ON DELETE SET NULL,
    resolved        INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE(user_id, question_id, item_type)
);

CREATE TABLE IF NOT EXISTS flashcards (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id     INTEGER REFERENCES questions(id) ON DELETE SET NULL,
    subject         TEXT,
    chapter         TEXT,
    front           TEXT    NOT NULL,
    back            TEXT    NOT NULL,
    interval_days   INTEGER NOT NULL DEFAULT 0,
    due_date        TEXT    NOT NULL,
    last_rating     TEXT,
    review_count    INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE(user_id, question_id)
);

CREATE TABLE IF NOT EXISTS study_materials (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id      INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    chapter_id      INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
    title           TEXT    NOT NULL,
    original_name   TEXT    NOT NULL,
    stored_path     TEXT    NOT NULL,
    page_count      INTEGER NOT NULL DEFAULT 0,
    extracted_text  TEXT    NOT NULL DEFAULT '',
    notes           TEXT    NOT NULL DEFAULT '',
    uploaded_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_subjects_user   ON subjects(user_id);
CREATE INDEX IF NOT EXISTS idx_questions_user  ON questions(user_id, subject, chapter);
CREATE INDEX IF NOT EXISTS idx_tests_user      ON mock_tests(user_id, status);
CREATE INDEX IF NOT EXISTS idx_sched_user_date ON study_schedules(user_id, session_date);
CREATE INDEX IF NOT EXISTS idx_sessions_user   ON study_sessions(user_id, session_date);
CREATE INDEX IF NOT EXISTS idx_flash_user_due  ON flashcards(user_id, due_date);
