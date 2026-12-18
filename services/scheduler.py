"""
Intelligent study planner.

`build_plan()` is a pure function (no database) so it can be unit tested.
It walks day by day from the start date and, for each day:

  1. Works out how many minutes the student can study (rest days and
     per-date overrides are respected) - we never plan more than this.
  2. Keeps only chapters whose exam is still in the future on that day
     (no sessions for an exam on/after its date).
  3. Recalculates every chapter's priority score for *that* day, because the
     urgency factor grows as the exam gets closer.
  4. Fills the day session by session, each time picking the chapter with the
     highest score. A chapter's score is divided by (1 + 0.5 x sessions it
     already got today) so one chapter cannot take the whole day, while a
     clearly higher-priority chapter can still get a second session.
  5. New study comes first. Revision time grows with weakness and is held
     back for the last week before each exam (weak chapters get practice
     sessions straight away), and in the final two days the subject gets a 1.5x boost
     plus a short final-revision slot for every chapter.
  6. Places sessions on the clock from the student's own start time with breaks in between.

The other functions save plans to the database and handle completing,
rescheduling and listing sessions.
"""

import math
from datetime import date, datetime, timedelta

from database.db_manager import execute, fetch_all, fetch_one, transaction
from services import adaptive_engine
from services.subject_service import available_minutes_on, get_settings, start_minutes

MAX_PLAN_DAYS = 60
MIN_SESSION_MIN = 15
FINAL_DAYS_BOOST = 1.5
FINAL_REVISION_DAYS = 2      # last N days before an exam = final revision
REVISION_WINDOW_DAYS = 7     # revision time is only planned in the last week before an exam
FINAL_REVISION_MIN = 30      # every planned chapter gets one short final-revision slot
SAME_DAY_PENALTY = 0.5       # each extra session of a chapter on the same day lowers its score


class ScheduleError(Exception):
    pass


def _round_up(minutes, step=5):
    return int(math.ceil(minutes / step) * step)


def is_weak(chapter):
    return (chapter.get("mock_accuracy") is not None
            and chapter["mock_accuracy"] < adaptive_engine.WEAK_ACCURACY_THRESHOLD)


def chapter_needs(chapter):
    """Minutes of new study still needed, and minutes of revision/practice.
    Revision time grows with weakness: 15% of the chapter's hours for a chapter
    you have mastered, up to 50% for a chapter where you scored 0%."""
    study = chapter["est_hours"] * 60 * (1 - chapter["completion_pct"] / 100)
    weakness = adaptive_engine.normalize_weakness(chapter.get("mock_accuracy"))
    revision = 0
    if chapter["revision_status"] != "Revised" or is_weak(chapter):
        revision = max(30, chapter["est_hours"] * 60 * (0.15 + 0.35 * weakness))
    return _round_up(study) if study > 0 else 0, _round_up(revision)


def _has_need(ch, days_to_exam):
    """Does this chapter still need time on a day that is `days_to_exam` before its exam?"""
    if ch["study_left"] > 0:
        return True
    # Weak chapters get practice time straight away; others wait for the final week
    if ch["revision_left"] > 0 and (days_to_exam <= REVISION_WINDOW_DAYS or is_weak(ch)):
        return True
    return ch["final_left"] > 0 and days_to_exam <= FINAL_REVISION_DAYS


def _reason_text(factors, chapter):
    parts = [f"exam in {factors['days_left']} day(s)"]
    if chapter.get("mock_accuracy") is not None:
        parts.append(f"mock accuracy {chapter['mock_accuracy']:.0f}%")
    else:
        parts.append("no mock data yet")
    parts.append(f"{factors['remaining'] * 100:.0f}% unfinished")
    parts.append(f"difficulty {chapter['difficulty']}/5")
    return "Priority " + f"{factors['score']:.2f}: " + ", ".join(parts)


def build_plan(chapters, settings, start_date, now=None, max_days=MAX_PLAN_DAYS, used_today=0):
    """
    chapters : list of dicts with keys id, subject_id, name, subject_name, exam_date (ISO),
               est_hours, difficulty, completion_pct, revision_status, mock_accuracy,
               subject_priority, subject_difficulty
    settings : dict from subject_service.get_settings()
    used_today : minutes of planned sessions already completed today (not planned again)
    Returns a list of session dicts (not saved).
    """
    now = now or datetime.now()
    session_len = int(settings["session_minutes"])
    break_len = int(settings["break_minutes"])
    preferred_start = start_minutes(settings)

    # Working copy with remaining needs
    work = []
    for ch in chapters:
        study, revision = chapter_needs(ch)
        if study + revision <= 0:
            continue
        work.append({**ch, "study_left": study, "revision_left": revision,
                     "final_left": FINAL_REVISION_MIN})
    if not work:
        return []

    last_exam = max(date.fromisoformat(c["exam_date"]) for c in work)
    end_date = min(last_exam - timedelta(days=1), start_date + timedelta(days=max_days - 1))

    plan = []
    day = start_date
    while day <= end_date:
        available = available_minutes_on(settings, day)

        # For today, do not plan in the past or beyond midnight
        day_start = preferred_start
        if day == now.date():
            minutes_now = now.hour * 60 + now.minute
            day_start = max(day_start, _round_up(minutes_now, 15))
        day_limit = 24 * 60 - 1
        if day == now.date():
            # Only the part of today that is left (minus breaks) can be used,
            # and time already completed today counts against today's availability
            time_left = max(0, day_limit - day_start)
            available = max(0, min(available - used_today,
                                   int(time_left * session_len / (session_len + break_len))))

        used = 0
        sessions_today = {}
        day_sessions = []
        while available - used >= MIN_SESSION_MIN:
            best, best_value, best_factors = None, -1, None
            for ch in work:
                exam = date.fromisoformat(ch["exam_date"])
                days_to_exam = (exam - day).days
                if days_to_exam <= 0:                 # never study for an exam on/after its date
                    continue
                if not _has_need(ch, days_to_exam):
                    continue
                # Re-score with the remaining syllabus after sessions already planned
                remaining_pct = 100 * (1 - ch["study_left"] / (ch["est_hours"] * 60)) if ch["est_hours"] else 100
                live = {**ch, "completion_pct": max(ch["completion_pct"], min(100, remaining_pct))}
                factors = adaptive_engine.score_chapter(live, day)
                if factors is None:
                    continue
                value = factors["weight"] / (1 + SAME_DAY_PENALTY * sessions_today.get(ch["id"], 0))
                if days_to_exam <= FINAL_REVISION_DAYS:
                    value *= FINAL_DAYS_BOOST
                if value > best_value:
                    best, best_value, best_factors = ch, value, factors
            if best is None:
                break

            days_to_exam = (date.fromisoformat(best["exam_date"]) - day).days
            final_days = days_to_exam <= FINAL_REVISION_DAYS
            if final_days and best["final_left"] > 0:
                pool, session_type = "final_left", "revision"
            elif best["study_left"] > 0:
                pool, session_type = "study_left", ("revision" if final_days else "study")
            else:
                pool, session_type = "revision_left", "revision"
            duration = min(session_len, available - used, max(MIN_SESSION_MIN, _round_up(best[pool])))
            if duration < MIN_SESSION_MIN:
                break
            best[pool] = max(0, best[pool] - duration)

            used += duration
            sessions_today[best["id"]] = sessions_today.get(best["id"], 0) + 1
            day_sessions.append({
                "subject_id": best["subject_id"], "chapter_id": best["id"],
                "subject_name": best["subject_name"], "chapter_name": best["name"],
                "session_date": day.isoformat(), "duration_min": int(duration),
                "session_type": session_type, "priority_score": best_factors["score"],
                "reason": _reason_text(best_factors, best),
            })

        # Place sessions on the clock. Shift earlier if they would run past midnight.
        total_span = sum(s["duration_min"] for s in day_sessions) + break_len * max(0, len(day_sessions) - 1)
        if day != now.date():
            day_start = max(0, min(day_start, day_limit - total_span))
        cursor = day_start
        for s in day_sessions:
            if cursor + s["duration_min"] > day_limit:
                break                               # no time left today (only possible for today)
            s["start_time"] = f"{cursor // 60:02d}:{cursor % 60:02d}"
            end = cursor + s["duration_min"]
            s["end_time"] = f"{end // 60:02d}:{end % 60:02d}"
            plan.append(s)
            cursor = end + break_len
        day += timedelta(days=1)
    return plan


# ---------------------------------------------------------------------------
# Database operations
# ---------------------------------------------------------------------------
def planning_chapters(user_id):
    from services.subject_service import get_chapters
    return [c for c in get_chapters(user_id) if adaptive_engine.needs_attention(c)]


def generate_and_save(user_id, status="pending", start_date=None):
    """Build a plan from today and save it with the given status ('pending' or 'proposed')."""
    settings = get_settings(user_id)
    today = date.today()
    done_today = fetch_one("SELECT COALESCE(SUM(duration_min), 0) AS m FROM study_schedules WHERE user_id = ? "
                           "AND status = 'completed' AND session_date = ?", (user_id, today.isoformat()))["m"]
    plan = build_plan(planning_chapters(user_id), settings, start_date or today, used_today=done_today)
    with transaction() as conn:
        for s in plan:
            conn.execute(
                "INSERT INTO study_schedules (user_id, subject_id, chapter_id, session_date, start_time, end_time, "
                "duration_min, session_type, status, priority_score, reason) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (user_id, s["subject_id"], s["chapter_id"], s["session_date"], s["start_time"], s["end_time"],
                 s["duration_min"], s["session_type"], status, s["priority_score"], s["reason"]))
    return plan


def regenerate_schedule(user_id):
    """Replace all future pending sessions with a fresh plan. History is never touched."""
    mark_missed_sessions(user_id)
    adaptive_engine.discard_proposal(user_id)
    execute("DELETE FROM study_schedules WHERE user_id = ? AND status = 'pending' AND session_date >= ?",
            (user_id, date.today().isoformat()))
    return generate_and_save(user_id, status="pending")


def mark_missed_sessions(user_id):
    """Pending sessions from earlier days become 'missed'."""
    execute("UPDATE study_schedules SET status = 'missed' WHERE user_id = ? AND status = 'pending' "
            "AND session_date < ?", (user_id, date.today().isoformat()))


def get_schedule(user_id, start, end, statuses=("pending", "completed", "missed")):
    placeholders = ",".join("?" * len(statuses))
    return fetch_all(
        "SELECT ss.*, s.name AS subject_name, c.name AS chapter_name, s.exam_date "
        "FROM study_schedules ss JOIN subjects s ON s.id = ss.subject_id "
        "LEFT JOIN chapters c ON c.id = ss.chapter_id "
        f"WHERE ss.user_id = ? AND ss.session_date BETWEEN ? AND ? AND ss.status IN ({placeholders}) "
        "ORDER BY ss.session_date, ss.start_time",
        (user_id, start.isoformat(), end.isoformat(), *statuses))


def get_missed_sessions(user_id):
    mark_missed_sessions(user_id)
    return fetch_all(
        "SELECT ss.*, s.name AS subject_name, c.name AS chapter_name, s.exam_date "
        "FROM study_schedules ss JOIN subjects s ON s.id = ss.subject_id "
        "LEFT JOIN chapters c ON c.id = ss.chapter_id "
        "WHERE ss.user_id = ? AND ss.status = 'missed' ORDER BY ss.session_date DESC", (user_id,))


def _get_owned_session(user_id, session_id):
    row = fetch_one("SELECT ss.*, s.exam_date FROM study_schedules ss JOIN subjects s ON s.id = ss.subject_id "
                    "WHERE ss.id = ? AND ss.user_id = ?", (session_id, user_id))
    if not row:
        raise ScheduleError("Session not found.")
    return row


def complete_session(user_id, session_id, update_progress=True):
    """Mark a session done, log the study time, and optionally advance chapter completion."""
    session = _get_owned_session(user_id, session_id)
    if session["status"] == "completed":
        raise ScheduleError("This session is already completed.")
    if session["status"] == "proposed":
        raise ScheduleError("Accept the proposed schedule first.")
    with transaction() as conn:
        conn.execute("UPDATE study_schedules SET status = 'completed', completed_at = ? WHERE id = ?",
                     (datetime.now().isoformat(timespec="seconds"), session_id))
        subject_name = conn.execute("SELECT name FROM subjects WHERE id = ?", (session["subject_id"],)).fetchone()[0]
        conn.execute(
            "INSERT INTO study_sessions (user_id, subject_id, chapter_id, subject_name, session_date, start_time, "
            "duration_min, source) VALUES (?, ?, ?, ?, ?, ?, ?, 'planner')",
            (user_id, session["subject_id"], session["chapter_id"], subject_name, date.today().isoformat(),
             session["start_time"], session["duration_min"]))
        if update_progress and session["chapter_id"]:
            chapter = conn.execute("SELECT est_hours, completion_pct FROM chapters WHERE id = ?",
                                   (session["chapter_id"],)).fetchone()
            if chapter:
                if session["session_type"] == "study":
                    gain = 100 * session["duration_min"] / (chapter["est_hours"] * 60)
                    conn.execute("UPDATE chapters SET completion_pct = MIN(100, completion_pct + ?) WHERE id = ?",
                                 (round(gain, 1), session["chapter_id"]))
                else:
                    conn.execute("UPDATE chapters SET revision_status = CASE WHEN revision_status = 'Not revised' "
                                 "THEN 'In progress' ELSE revision_status END WHERE id = ?", (session["chapter_id"],))


def reschedule_session(user_id, session_id, new_date, new_start):
    """Move a pending or missed session. It must stay before the exam and not be in the past."""
    session = _get_owned_session(user_id, session_id)
    if session["status"] not in ("pending", "missed"):
        raise ScheduleError("Only pending or missed sessions can be rescheduled.")
    if new_date < date.today():
        raise ScheduleError("You cannot move a session into the past.")
    if new_date >= date.fromisoformat(session["exam_date"]):
        raise ScheduleError("The new date must be before the exam date.")
    start_minutes = new_start.hour * 60 + new_start.minute
    end_minutes = start_minutes + session["duration_min"]
    if end_minutes >= 24 * 60:
        raise ScheduleError("The session would run past midnight. Choose an earlier time.")
    end_time = f"{end_minutes // 60:02d}:{end_minutes % 60:02d}"
    execute("UPDATE study_schedules SET session_date = ?, start_time = ?, end_time = ?, status = 'pending' "
            "WHERE id = ?", (new_date.isoformat(), new_start.strftime("%H:%M"), end_time, session_id))


def delete_session(user_id, session_id):
    session = _get_owned_session(user_id, session_id)
    if session["status"] == "completed":
        raise ScheduleError("Completed sessions are part of your history and cannot be deleted.")
    execute("DELETE FROM study_schedules WHERE id = ?", (session_id,))


def session_counts(user_id, start=None, end=None):
    mark_missed_sessions(user_id)
    sql = "SELECT status, COUNT(*) AS n FROM study_schedules WHERE user_id = ? AND status != 'proposed'"
    params = [user_id]
    if start and end:
        sql += " AND session_date BETWEEN ? AND ?"
        params += [start.isoformat(), end.isoformat()]
    rows = fetch_all(sql + " GROUP BY status", params)
    return {r["status"]: r["n"] for r in rows}
