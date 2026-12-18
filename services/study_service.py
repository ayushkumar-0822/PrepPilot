"""
Logged study time: total hours, daily hours and the study streak.
"""

from datetime import date, datetime, timedelta

from database.db_manager import execute, fetch_all, fetch_one


def log_study_session(user_id, duration_min, subject_id=None, chapter_id=None, source="timer",
                      session_date=None, start_time=None):
    if duration_min <= 0:
        return None
    subject_name = None
    if subject_id:
        row = fetch_one("SELECT name FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))
        if not row:
            raise ValueError("Subject not found.")
        subject_name = row["name"]
    session_date = session_date or date.today()
    start_time = start_time or datetime.now().strftime("%H:%M")
    new_id, _ = execute(
        "INSERT INTO study_sessions (user_id, subject_id, chapter_id, subject_name, session_date, start_time, "
        "duration_min, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, subject_id, chapter_id, subject_name, session_date.isoformat(), start_time,
         round(float(duration_min), 1), source),
    )
    return new_id


def total_study_hours(user_id):
    row = fetch_one("SELECT COALESCE(SUM(duration_min), 0) AS m FROM study_sessions WHERE user_id = ?", (user_id,))
    return round(row["m"] / 60, 1)


def daily_study_minutes(user_id, start, end):
    """Returns {date_iso: minutes} for every day in [start, end] (days with no study = 0)."""
    rows = fetch_all(
        "SELECT session_date, SUM(duration_min) AS minutes FROM study_sessions "
        "WHERE user_id = ? AND session_date BETWEEN ? AND ? GROUP BY session_date",
        (user_id, start.isoformat(), end.isoformat()),
    )
    found = {r["session_date"]: r["minutes"] for r in rows}
    result = {}
    day = start
    while day <= end:
        result[day.isoformat()] = found.get(day.isoformat(), 0)
        day += timedelta(days=1)
    return result


def study_streak(user_id, today=None):
    """Number of consecutive days with logged study, ending today (or yesterday if
    the student has not studied yet today - the streak is not broken until the day ends)."""
    today = today or date.today()
    rows = fetch_all("SELECT DISTINCT session_date FROM study_sessions WHERE user_id = ? AND duration_min > 0",
                     (user_id,))
    days = {date.fromisoformat(r["session_date"]) for r in rows}
    current = today if today in days else today - timedelta(days=1)
    streak = 0
    while current in days:
        streak += 1
        current -= timedelta(days=1)
    return streak


def recent_sessions(user_id, limit=10):
    return fetch_all("SELECT * FROM study_sessions WHERE user_id = ? ORDER BY session_date DESC, id DESC LIMIT ?",
                     (user_id, limit))


def all_sessions(user_id):
    return fetch_all("SELECT * FROM study_sessions WHERE user_id = ? ORDER BY session_date", (user_id,))
