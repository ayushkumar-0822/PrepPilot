"""
Database manager for PrepPilot.

All SQL access goes through the small helper functions in this file.
Every query uses "?" placeholders (parameterized queries) so user input
can never be executed as SQL (prevents SQL injection).

The database file location can be changed with the PREPPILOT_DB environment
variable - the automated tests use this to work on a temporary database.
"""

import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "preppilot.db")


def get_db_path():
    return os.environ.get("PREPPILOT_DB", DEFAULT_DB_PATH)


def get_connection():
    """Open a connection with foreign keys enforced and rows usable like dicts."""
    db_path = get_db_path()
    folder = os.path.dirname(db_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction():
    """Use as: with transaction() as conn: ...  Commits on success, rolls back on error."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql, params=()):
    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def fetch_one(sql, params=()):
    conn = get_connection()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def execute(sql, params=()):
    """Run an INSERT/UPDATE/DELETE. Returns (lastrowid, rowcount)."""
    with transaction() as conn:
        cursor = conn.execute(sql, params)
        return cursor.lastrowid, cursor.rowcount


def execute_many(sql, list_of_params):
    with transaction() as conn:
        conn.executemany(sql, list_of_params)


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
SCHEMA = """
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
    pomodoro_break_min  INTEGER NOT NULL DEFAULT 5,
    start_time          TEXT    NOT NULL DEFAULT '09:00',   -- exact time the first session starts
    weekday_hours       TEXT    NOT NULL DEFAULT '{}',      -- JSON {"0": 2.5, ...} different hours per weekday
    minutes_per_question REAL   NOT NULL DEFAULT 1.5,       -- default mock test time per question
    default_num_questions INTEGER NOT NULL DEFAULT 10,
    negative_fraction   REAL    NOT NULL DEFAULT 0.25,      -- share of marks lost for a wrong answer
    fc_difficult_days   INTEGER NOT NULL DEFAULT 1,         -- flashcard repeat intervals
    fc_medium_days      INTEGER NOT NULL DEFAULT 3,
    fc_easy_days        INTEGER NOT NULL DEFAULT 7,
    setup_done          INTEGER NOT NULL DEFAULT 0          -- 1 after the first-run setup wizard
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
"""


# Columns added after the first version. Older databases get them automatically,
# so existing students keep all their data when they update PrepPilot.
NEW_SETTINGS_COLUMNS = {
    "start_time": "TEXT NOT NULL DEFAULT '09:00'",
    "weekday_hours": "TEXT NOT NULL DEFAULT '{}'",
    "minutes_per_question": "REAL NOT NULL DEFAULT 1.5",
    "default_num_questions": "INTEGER NOT NULL DEFAULT 10",
    "negative_fraction": "REAL NOT NULL DEFAULT 0.25",
    "fc_difficult_days": "INTEGER NOT NULL DEFAULT 1",
    "fc_medium_days": "INTEGER NOT NULL DEFAULT 3",
    "fc_easy_days": "INTEGER NOT NULL DEFAULT 7",
    "setup_done": "INTEGER NOT NULL DEFAULT 0",
}


def _migrate(conn):
    existing = {row[1] for row in conn.execute("PRAGMA table_info(user_settings)").fetchall()}
    for column, definition in NEW_SETTINGS_COLUMNS.items():
        if column not in existing:
            conn.execute(f"ALTER TABLE user_settings ADD COLUMN {column} {definition}")
            if column == "start_time":
                # Keep the start time the student had chosen with the old "preferred time" option
                conn.execute("UPDATE user_settings SET start_time = CASE preferred_time "
                             "WHEN 'Early morning' THEN '06:00' WHEN 'Afternoon' THEN '14:00' "
                             "WHEN 'Evening' THEN '18:00' WHEN 'Night' THEN '21:00' ELSE '09:00' END")


def init_db():
    """Create all tables if they do not exist and upgrade older databases. Safe to call on every start."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.commit()
    finally:
        conn.close()
