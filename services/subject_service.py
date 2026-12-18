"""
Subjects, chapters and the student's study settings.
"""

import json
from datetime import date, time, timedelta

from database.db_manager import execute, fetch_all, fetch_one, transaction

PRIORITIES = ["Low", "Medium", "High"]
SUBJECT_DIFFICULTIES = ["Easy", "Medium", "Hard"]
REVISION_STATUSES = ["Not revised", "In progress", "Revised"]
PREFERRED_TIMES = {"Early morning": 6, "Morning": 9, "Afternoon": 14, "Evening": 18, "Night": 21}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class SubjectError(Exception):
    pass


# ---------------------------------------------------------------------------
# Subjects
# ---------------------------------------------------------------------------
def _validate_subject(name, exam_date, total_marks, duration, target_marks):
    if not name.strip():
        raise SubjectError("Subject name is required.")
    if total_marks <= 0:
        raise SubjectError("Total marks must be greater than 0.")
    if not (0 <= target_marks <= total_marks):
        raise SubjectError("Target marks must be between 0 and the total marks.")
    if duration <= 0:
        raise SubjectError("Exam duration must be greater than 0.")
    if not isinstance(exam_date, date):
        raise SubjectError("Please choose a valid exam date.")


def add_subject(user_id, name, exam_date, total_marks, duration, priority, difficulty, target_marks):
    _validate_subject(name, exam_date, total_marks, duration, target_marks)
    if fetch_one("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?)", (user_id, name.strip())):
        raise SubjectError("You already have a subject with this name.")
    new_id, _ = execute(
        "INSERT INTO subjects (user_id, name, exam_date, total_marks, exam_duration_min, priority, difficulty, "
        "target_marks) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, name.strip(), exam_date.isoformat(), int(total_marks), int(duration), priority, difficulty,
         int(target_marks)),
    )
    return new_id


def update_subject(user_id, subject_id, name, exam_date, total_marks, duration, priority, difficulty, target_marks):
    _validate_subject(name, exam_date, total_marks, duration, target_marks)
    clash = fetch_one("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?) AND id != ?",
                      (user_id, name.strip(), subject_id))
    if clash:
        raise SubjectError("Another subject already uses this name.")
    old = get_subject(user_id, subject_id)
    if not old:
        raise SubjectError("Subject not found.")
    with transaction() as conn:
        conn.execute(
            "UPDATE subjects SET name=?, exam_date=?, total_marks=?, exam_duration_min=?, priority=?, difficulty=?, "
            "target_marks=? WHERE id=? AND user_id=?",
            (name.strip(), exam_date.isoformat(), int(total_marks), int(duration), priority, difficulty,
             int(target_marks), subject_id, user_id),
        )
        # Keep question bank entries linked to the renamed subject
        if old["name"] != name.strip():
            conn.execute("UPDATE questions SET subject = ? WHERE user_id = ? AND subject = ?",
                         (name.strip(), user_id, old["name"]))


def add_subject_with_chapters(user_id, name, exam_date, total_marks, duration, priority, difficulty, target_marks,
                              chapters):
    """Create a subject and its chapters together. chapters = [(name, hours, difficulty, completion), ...].
    Everything is validated first, so a bad chapter never leaves a half-saved subject behind."""
    _validate_subject(name, exam_date, total_marks, duration, target_marks)
    if not chapters:
        raise SubjectError(f"{name}: add at least one chapter.")
    seen = set()
    for ch_name, hours, ch_difficulty, completion in chapters:
        _validate_chapter(ch_name, hours, ch_difficulty, completion)
        if ch_name.strip().lower() in seen:
            raise SubjectError(f"{name}: the chapter '{ch_name}' appears twice.")
        seen.add(ch_name.strip().lower())
    if fetch_one("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?)", (user_id, name.strip())):
        raise SubjectError(f"You already have a subject called '{name.strip()}'.")
    with transaction() as conn:
        subject_id = conn.execute(
            "INSERT INTO subjects (user_id, name, exam_date, total_marks, exam_duration_min, priority, difficulty, "
            "target_marks) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, name.strip(), exam_date.isoformat(), int(total_marks), int(duration), priority, difficulty,
             int(target_marks))).lastrowid
        for ch_name, hours, ch_difficulty, completion in chapters:
            conn.execute("INSERT INTO chapters (subject_id, name, est_hours, difficulty, completion_pct) "
                         "VALUES (?, ?, ?, ?, ?)",
                         (subject_id, ch_name.strip(), float(hours), int(ch_difficulty), float(completion)))
    return subject_id


def set_exam_date(user_id, subject_id, exam_date):
    """Quick edit used by the dashboard."""
    if not isinstance(exam_date, date):
        raise SubjectError("Please choose a valid exam date.")
    _, count = execute("UPDATE subjects SET exam_date = ? WHERE id = ? AND user_id = ?",
                       (exam_date.isoformat(), subject_id, user_id))
    if count == 0:
        raise SubjectError("Subject not found.")


def delete_subject(user_id, subject_id):
    """Deletes the subject, its chapters and its planned sessions (ON DELETE CASCADE).
    Logged study time and mock test history are kept."""
    execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))


def get_subject(user_id, subject_id):
    return fetch_one("SELECT * FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))


def get_subjects(user_id):
    """All subjects with chapter-based completion and days left."""
    subjects = fetch_all(
        """SELECT s.*,
                  COUNT(c.id) AS chapter_count,
                  COALESCE(SUM(c.est_hours), 0) AS total_hours,
                  COALESCE(SUM(c.est_hours * c.completion_pct / 100.0), 0) AS done_hours,
                  AVG(c.mock_accuracy) AS avg_accuracy
           FROM subjects s LEFT JOIN chapters c ON c.subject_id = s.id
           WHERE s.user_id = ?
           GROUP BY s.id ORDER BY s.exam_date, s.name""",
        (user_id,),
    )
    today = date.today()
    for s in subjects:
        # Completion is weighted by estimated hours so big chapters count more
        s["completion_pct"] = round(100 * s["done_hours"] / s["total_hours"], 1) if s["total_hours"] else 0.0
        s["days_left"] = (date.fromisoformat(s["exam_date"]) - today).days
    return subjects


def overall_completion(user_id):
    row = fetch_one(
        """SELECT COALESCE(SUM(c.est_hours), 0) AS total, COALESCE(SUM(c.est_hours * c.completion_pct / 100.0), 0) AS done
           FROM chapters c JOIN subjects s ON s.id = c.subject_id WHERE s.user_id = ?""",
        (user_id,),
    )
    return round(100 * row["done"] / row["total"], 1) if row["total"] else 0.0


# ---------------------------------------------------------------------------
# Chapters
# ---------------------------------------------------------------------------
def _validate_chapter(name, est_hours, difficulty, completion):
    if not name.strip():
        raise SubjectError("Chapter name is required.")
    if est_hours <= 0:
        raise SubjectError("Estimated hours must be greater than 0.")
    if not (1 <= difficulty <= 5):
        raise SubjectError("Difficulty must be between 1 and 5.")
    if not (0 <= completion <= 100):
        raise SubjectError("Completion must be between 0 and 100.")


def _owns_subject(user_id, subject_id):
    if not get_subject(user_id, subject_id):
        raise SubjectError("Subject not found.")


def add_chapter(user_id, subject_id, name, est_hours, difficulty, completion=0, revision_status="Not revised"):
    _owns_subject(user_id, subject_id)
    _validate_chapter(name, est_hours, difficulty, completion)
    if fetch_one("SELECT id FROM chapters WHERE subject_id = ? AND lower(name) = lower(?)", (subject_id, name.strip())):
        raise SubjectError("This subject already has a chapter with that name.")
    new_id, _ = execute(
        "INSERT INTO chapters (subject_id, name, est_hours, difficulty, completion_pct, revision_status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (subject_id, name.strip(), float(est_hours), int(difficulty), float(completion), revision_status),
    )
    return new_id


def get_chapter(user_id, chapter_id):
    return fetch_one(
        "SELECT c.*, s.name AS subject_name FROM chapters c JOIN subjects s ON s.id = c.subject_id "
        "WHERE c.id = ? AND s.user_id = ?", (chapter_id, user_id))


def update_chapter(user_id, chapter_id, name, est_hours, difficulty, completion, revision_status):
    chapter = get_chapter(user_id, chapter_id)
    if not chapter:
        raise SubjectError("Chapter not found.")
    _validate_chapter(name, est_hours, difficulty, completion)
    clash = fetch_one("SELECT id FROM chapters WHERE subject_id = ? AND lower(name) = lower(?) AND id != ?",
                      (chapter["subject_id"], name.strip(), chapter_id))
    if clash:
        raise SubjectError("Another chapter in this subject already uses that name.")
    last_revised = chapter["last_revised"]
    if revision_status == "Revised" and chapter["revision_status"] != "Revised":
        last_revised = date.today().isoformat()
    with transaction() as conn:
        conn.execute(
            "UPDATE chapters SET name=?, est_hours=?, difficulty=?, completion_pct=?, revision_status=?, "
            "last_revised=? WHERE id=?",
            (name.strip(), float(est_hours), int(difficulty), float(completion), revision_status, last_revised,
             chapter_id),
        )
        if chapter["name"] != name.strip():
            conn.execute("UPDATE questions SET chapter = ? WHERE user_id = ? AND subject = ? AND chapter = ?",
                         (name.strip(), user_id, chapter["subject_name"], chapter["name"]))


def update_chapter_progress(user_id, chapter_id, completion, revision_status=None):
    chapter = get_chapter(user_id, chapter_id)
    if not chapter:
        raise SubjectError("Chapter not found.")
    completion = max(0.0, min(100.0, float(completion)))
    status = revision_status or chapter["revision_status"]
    last_revised = chapter["last_revised"]
    if status == "Revised" and chapter["revision_status"] != "Revised":
        last_revised = date.today().isoformat()
    execute("UPDATE chapters SET completion_pct = ?, revision_status = ?, last_revised = ? WHERE id = ?",
            (completion, status, last_revised, chapter_id))


def mark_chapter_revised(user_id, chapter_id):
    chapter = get_chapter(user_id, chapter_id)
    if not chapter:
        raise SubjectError("Chapter not found.")
    execute("UPDATE chapters SET revision_status = 'Revised', last_revised = ? WHERE id = ?",
            (date.today().isoformat(), chapter_id))


def delete_chapter(user_id, chapter_id):
    if not get_chapter(user_id, chapter_id):
        raise SubjectError("Chapter not found.")
    execute("DELETE FROM chapters WHERE id = ?", (chapter_id,))


def get_chapters(user_id, subject_id=None):
    sql = ("SELECT c.*, s.name AS subject_name, s.exam_date, s.priority AS subject_priority, "
           "s.difficulty AS subject_difficulty FROM chapters c JOIN subjects s ON s.id = c.subject_id "
           "WHERE s.user_id = ?")
    params = [user_id]
    if subject_id:
        sql += " AND s.id = ?"
        params.append(subject_id)
    sql += " ORDER BY s.exam_date, s.name, c.id"
    return fetch_all(sql, params)


def find_chapter_by_name(user_id, subject_name, chapter_name):
    return fetch_one(
        "SELECT c.* FROM chapters c JOIN subjects s ON s.id = c.subject_id "
        "WHERE s.user_id = ? AND lower(s.name) = lower(?) AND lower(c.name) = lower(?)",
        (user_id, subject_name, chapter_name))


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def get_settings(user_id):
    settings = fetch_one("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
    if settings is None:
        execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))
        settings = fetch_one("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
    settings["rest_days_list"] = [int(d) for d in settings["rest_days"].split(",") if d.strip() != ""]
    settings["overrides"] = json.loads(settings["day_overrides"] or "{}")
    settings["weekday_hours_map"] = {int(k): float(v) for k, v in json.loads(settings["weekday_hours"] or "{}").items()}
    return settings


def parse_time(value):
    """'HH:MM' or a datetime.time -> datetime.time. Raises SubjectError for bad input."""
    if isinstance(value, time):
        return value
    try:
        hour, minute = str(value).strip().split(":")[:2]
        return time(int(hour), int(minute))
    except (ValueError, TypeError):
        raise SubjectError("Start time must look like 09:30.")


def start_minutes(settings):
    """Minutes after midnight at which the first study session of a day starts."""
    if settings.get("start_time"):
        t = parse_time(settings["start_time"])
        return t.hour * 60 + t.minute
    return PREFERRED_TIMES.get(settings.get("preferred_time"), 9) * 60


def update_study_preferences(user_id, daily_hours, start_time, session_minutes, break_minutes, rest_days,
                             weekday_hours=None):
    """Save the student's own study routine.
    weekday_hours: optional {weekday_number: hours} for different hours on different days (0 = Monday)."""
    if not (0 <= daily_hours <= 16):
        raise SubjectError("Daily study hours must be between 0 and 16.")
    if not (15 <= session_minutes <= 180):
        raise SubjectError("Session length must be between 15 and 180 minutes.")
    if not (0 <= break_minutes <= 60):
        raise SubjectError("Break length must be between 0 and 60 minutes.")
    if len(rest_days) >= 7:
        raise SubjectError("At least one day per week must be a study day.")
    start = parse_time(start_time)
    weekday_hours = {int(k): float(v) for k, v in (weekday_hours or {}).items()}
    if any(not (0 <= h <= 16) for h in weekday_hours.values()):
        raise SubjectError("Hours for each weekday must be between 0 and 16.")
    execute(
        "UPDATE user_settings SET daily_hours=?, start_time=?, session_minutes=?, break_minutes=?, rest_days=?, "
        "weekday_hours=? WHERE user_id=?",
        (float(daily_hours), start.strftime("%H:%M"), int(session_minutes), int(break_minutes),
         ",".join(str(d) for d in sorted(rest_days)), json.dumps({str(k): v for k, v in weekday_hours.items()}),
         user_id),
    )


def set_day_override(user_id, day, hours):
    """Change availability for one specific date (e.g. 0 hours on a family function day)."""
    if not (0 <= hours <= 16):
        raise SubjectError("Hours must be between 0 and 16.")
    settings = get_settings(user_id)
    overrides = settings["overrides"]
    overrides[day.isoformat()] = float(hours)
    execute("UPDATE user_settings SET day_overrides = ? WHERE user_id = ?", (json.dumps(overrides), user_id))


def remove_day_override(user_id, day_iso):
    settings = get_settings(user_id)
    overrides = settings["overrides"]
    overrides.pop(day_iso, None)
    execute("UPDATE user_settings SET day_overrides = ? WHERE user_id = ?", (json.dumps(overrides), user_id))


def update_pomodoro_settings(user_id, study_min, break_min):
    if not (1 <= study_min <= 180) or not (1 <= break_min <= 60):
        raise SubjectError("Study time must be 1-180 minutes and break time 1-60 minutes.")
    execute("UPDATE user_settings SET pomodoro_study_min = ?, pomodoro_break_min = ? WHERE user_id = ?",
            (int(study_min), int(break_min), user_id))


def update_exam_settings(user_id, minutes_per_question, default_num_questions, negative_fraction):
    """Defaults used when creating a mock test (each test can still change them)."""
    if not (0.25 <= minutes_per_question <= 30):
        raise SubjectError("Minutes per question must be between 0.25 and 30.")
    if not (1 <= default_num_questions <= 200):
        raise SubjectError("Default number of questions must be between 1 and 200.")
    if not (0 < negative_fraction <= 1):
        raise SubjectError("Negative marking must be more than 0 and at most 1 (the full marks).")
    execute("UPDATE user_settings SET minutes_per_question = ?, default_num_questions = ?, negative_fraction = ? "
            "WHERE user_id = ?", (float(minutes_per_question), int(default_num_questions), float(negative_fraction),
                                  user_id))


def update_flashcard_settings(user_id, difficult_days, medium_days, easy_days):
    """How many days later a flashcard comes back after each rating."""
    if not (1 <= difficult_days <= medium_days <= easy_days <= 365):
        raise SubjectError("Use 1-365 days, with Difficult ≤ Medium ≤ Easy.")
    execute("UPDATE user_settings SET fc_difficult_days = ?, fc_medium_days = ?, fc_easy_days = ? WHERE user_id = ?",
            (int(difficult_days), int(medium_days), int(easy_days), user_id))


def set_setup_done(user_id, done=True):
    execute("UPDATE user_settings SET setup_done = ? WHERE user_id = ?", (1 if done else 0, user_id))


def hours_for_weekday(settings, weekday):
    return settings["weekday_hours_map"].get(weekday, settings["daily_hours"])


def available_minutes_on(settings, day):
    """Study minutes available on a date. Order: a one-off date change, then rest days,
    then the hours set for that weekday, then the normal daily hours."""
    key = day.isoformat()
    if key in settings.get("overrides", {}):
        return int(round(settings["overrides"][key] * 60))
    if day.weekday() in settings.get("rest_days_list", []):
        return 0
    hours = settings.get("weekday_hours_map", {}).get(day.weekday(), settings["daily_hours"])
    return int(round(hours * 60))


# ---------------------------------------------------------------------------
# Demo data
# ---------------------------------------------------------------------------
DEMO_SUBJECTS = [
    # name, days until exam, priority, difficulty, [(chapter, hours, difficulty, completion)]
    ("Financial Management", 18, "High", "Hard", [
        ("Time Value of Money", 6, 3, 80), ("Capital Budgeting", 8, 4, 50),
        ("Cost of Capital", 6, 4, 30), ("Working Capital Management", 7, 3, 10)]),
    ("Business Law", 25, "Medium", "Medium", [
        ("Indian Contract Act, 1872", 8, 3, 70), ("Sale of Goods Act, 1930", 5, 2, 40),
        ("Negotiable Instruments Act, 1881", 5, 3, 20), ("Indian Partnership Act, 1932", 4, 2, 0)]),
    ("Cost Accounting", 32, "Medium", "Hard", [
        ("Cost Concepts and Cost Sheet", 4, 2, 90), ("Material Cost Control", 6, 3, 60),
        ("Labour Cost", 5, 3, 20), ("Marginal Costing and CVP Analysis", 7, 4, 0)]),
]


def load_demo_subjects(user_id):
    """Creates the three demo subjects whose chapter names match the sample question bank.
    Subjects that already exist are skipped. Returns the number of subjects created."""
    created = 0
    today = date.today()
    for name, days, priority, difficulty, chapters in DEMO_SUBJECTS:
        if fetch_one("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?)", (user_id, name)):
            continue
        subject_id = add_subject(user_id, name, today + timedelta(days=days), 100, 180, priority, difficulty, 60)
        for ch_name, hours, ch_diff, completion in chapters:
            add_chapter(user_id, subject_id, ch_name, hours, ch_diff, completion)
        created += 1
    return created


def demo_subject_ids(user_id):
    """Subjects that are still the untouched demo version (same name AND exactly the demo chapters).
    A subject the student picked from the library with the same name is never treated as demo."""
    ids = []
    for name, _, _, _, chapters in DEMO_SUBJECTS:
        row = fetch_one("SELECT id FROM subjects WHERE user_id = ? AND name = ?", (user_id, name))
        if not row:
            continue
        names = {r["name"] for r in fetch_all("SELECT name FROM chapters WHERE subject_id = ?", (row["id"],))}
        if names == {c[0] for c in chapters}:
            ids.append(row["id"])
    return ids


def remove_demo_data(user_id, include_sample_questions=True):
    """Delete the demo subjects (and optionally the sample questions) so the student can start with their own.
    Mock test history is kept. Returns (subjects_removed, questions_removed)."""
    ids = demo_subject_ids(user_id)
    with transaction() as conn:
        subjects = 0
        if ids:
            subjects = conn.execute("DELETE FROM subjects WHERE user_id = ? AND id IN (%s)" % ",".join("?" * len(ids)),
                                    (user_id, *ids)).rowcount
        questions = 0
        if include_sample_questions:
            questions = conn.execute("DELETE FROM questions WHERE user_id = ? AND is_sample = 1", (user_id,)).rowcount
    return subjects, questions


def reset_all_data(user_id):
    """Erase everything this student has entered (the account itself stays) and restore default settings."""
    import os
    from services.material_service import upload_dir
    for row in fetch_all("SELECT stored_path FROM study_materials WHERE user_id = ?", (user_id,)):
        path = os.path.join(upload_dir(), row["stored_path"])
        if os.path.exists(path):
            os.remove(path)
    with transaction() as conn:
        for table in ("study_materials", "flashcards", "revision_items", "study_schedules", "study_sessions",
                      "mock_tests", "questions", "subjects", "user_settings"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        conn.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))
