"""
Adaptive study planning engine - the main unique feature of PrepPilot.

For every unfinished or weak chapter we calculate four factors, each normalised
to the range 0..1, and combine them with fixed weights:

    Priority Score = Urgency x 0.30 + Weakness x 0.35 + Remaining x 0.20 + Difficulty x 0.15

  * Urgency    : 1.0 when the exam is tomorrow, falling linearly to 0.0 at 60+ days away.
  * Weakness   : 1 - (recent mock accuracy / 100). Chapters never tested get a neutral 0.5.
  * Remaining  : 1 - (completion % / 100).
  * Difficulty : (chapter difficulty rating - 1) / 4, so rating 1 -> 0.0 and rating 5 -> 1.0.

The scheduler then gives study time to chapters in proportion to their score
(adjusted slightly by the subject's priority and difficulty).

After every mock test we:
  1. save the results (done by exam_engine),
  2. update chapter-level accuracy,
  3. identify weak chapters,
  4. recalculate priority scores,
  5. generate a *proposed* timetable,
  6. explain what changed and why.
The student then accepts the proposal or keeps the current timetable.
"""

from datetime import date

from database.db_manager import execute, fetch_all, transaction

WEIGHTS = {"urgency": 0.30, "weakness": 0.35, "remaining": 0.20, "difficulty": 0.15}
URGENCY_HORIZON_DAYS = 60
NEUTRAL_WEAKNESS = 0.5
WEAK_ACCURACY_THRESHOLD = 60       # below this accuracy a chapter is "weak"
RECENT_ANSWERS_PER_CHAPTER = 20    # accuracy uses the most recent N answers of a chapter

# Small multipliers so the student's own subject settings also influence the plan
PRIORITY_MULTIPLIER = {"Low": 0.8, "Medium": 1.0, "High": 1.25}
SUBJECT_DIFFICULTY_MULTIPLIER = {"Easy": 0.9, "Medium": 1.0, "Hard": 1.1}


# ---------------------------------------------------------------------------
# Pure functions (easy to unit test)
# ---------------------------------------------------------------------------
def normalize_urgency(days_left, horizon=URGENCY_HORIZON_DAYS):
    """1.0 for an exam tomorrow, 0.0 for an exam `horizon` or more days away.
    Returns None when the exam is today or already over (nothing to schedule)."""
    if days_left is None or days_left <= 0:
        return None
    capped = min(days_left, horizon)
    return round(1 - (capped - 1) / (horizon - 1), 4)


def normalize_weakness(accuracy):
    if accuracy is None:
        return NEUTRAL_WEAKNESS
    return round(1 - max(0.0, min(100.0, accuracy)) / 100, 4)


def normalize_remaining(completion_pct):
    return round(1 - max(0.0, min(100.0, completion_pct)) / 100, 4)


def normalize_difficulty(rating):
    return round((max(1, min(5, rating)) - 1) / 4, 4)


def priority_score(urgency, weakness, remaining, difficulty):
    return round(urgency * WEIGHTS["urgency"] + weakness * WEIGHTS["weakness"]
                 + remaining * WEIGHTS["remaining"] + difficulty * WEIGHTS["difficulty"], 4)


def allocation_weight(score, subject_priority="Medium", subject_difficulty="Medium"):
    return score * PRIORITY_MULTIPLIER.get(subject_priority, 1.0) * \
        SUBJECT_DIFFICULTY_MULTIPLIER.get(subject_difficulty, 1.0)


def needs_attention(chapter):
    """A chapter is planned if it is unfinished, weak or not yet revised."""
    weak = chapter.get("mock_accuracy") is not None and chapter["mock_accuracy"] < WEAK_ACCURACY_THRESHOLD
    return chapter["completion_pct"] < 100 or weak or chapter["revision_status"] != "Revised"


def score_chapter(chapter, today):
    """Returns a dict of the normalised factors and the score, or None if the exam has passed."""
    days_left = (date.fromisoformat(chapter["exam_date"]) - today).days
    urgency = normalize_urgency(days_left)
    if urgency is None:
        return None
    factors = {
        "days_left": days_left,
        "urgency": urgency,
        "weakness": normalize_weakness(chapter.get("mock_accuracy")),
        "remaining": normalize_remaining(chapter["completion_pct"]),
        "difficulty": normalize_difficulty(chapter["difficulty"]),
    }
    factors["score"] = priority_score(factors["urgency"], factors["weakness"],
                                      factors["remaining"], factors["difficulty"])
    factors["weight"] = allocation_weight(factors["score"], chapter.get("subject_priority", "Medium"),
                                          chapter.get("subject_difficulty", "Medium"))
    return factors


# ---------------------------------------------------------------------------
# Database-backed functions
# ---------------------------------------------------------------------------
def chapter_priorities(user_id, today=None):
    """All plannable chapters with their factors, highest priority first."""
    from services.subject_service import get_chapters
    today = today or date.today()
    results = []
    for chapter in get_chapters(user_id):
        if not needs_attention(chapter):
            continue
        factors = score_chapter(chapter, today)
        if factors is None:
            continue
        results.append({**chapter, **factors})
    results.sort(key=lambda c: c["score"], reverse=True)
    return results


def weak_chapters(user_id):
    return fetch_all(
        "SELECT c.*, s.name AS subject_name FROM chapters c JOIN subjects s ON s.id = c.subject_id "
        "WHERE s.user_id = ? AND c.mock_accuracy IS NOT NULL AND c.mock_accuracy < ? ORDER BY c.mock_accuracy",
        (user_id, WEAK_ACCURACY_THRESHOLD))


def update_chapter_performance(user_id, test_id):
    """Recalculate accuracy for every chapter that appeared in the given test.
    Accuracy = correct answers / questions asked, over the chapter's most recent answers.
    Returns {(subject, chapter): accuracy_in_this_test}."""
    test_rows = fetch_all(
        "SELECT a.subject, a.chapter, COUNT(*) AS asked, SUM(COALESCE(a.is_correct, 0)) AS correct "
        "FROM mock_test_answers a JOIN mock_tests t ON t.id = a.mock_test_id "
        "WHERE t.id = ? AND t.user_id = ? GROUP BY a.subject, a.chapter", (test_id, user_id))
    this_test = {}
    with transaction() as conn:
        for row in test_rows:
            this_test[(row["subject"], row["chapter"])] = round(100 * row["correct"] / row["asked"], 1)
            recent = conn.execute(
                "SELECT COALESCE(a.is_correct, 0) AS ok FROM mock_test_answers a "
                "JOIN mock_tests t ON t.id = a.mock_test_id "
                "WHERE t.user_id = ? AND t.status = 'submitted' AND lower(a.subject) = lower(?) "
                "AND lower(a.chapter) = lower(?) ORDER BY t.submitted_at DESC, a.id DESC LIMIT ?",
                (user_id, row["subject"], row["chapter"], RECENT_ANSWERS_PER_CHAPTER)).fetchall()
            total_asked = conn.execute(
                "SELECT COUNT(*) FROM mock_test_answers a JOIN mock_tests t ON t.id = a.mock_test_id "
                "WHERE t.user_id = ? AND t.status = 'submitted' AND lower(a.subject) = lower(?) "
                "AND lower(a.chapter) = lower(?)", (user_id, row["subject"], row["chapter"])).fetchone()[0]
            if not recent:
                continue
            accuracy = round(100 * sum(r["ok"] for r in recent) / len(recent), 1)
            conn.execute(
                "UPDATE chapters SET mock_accuracy = ?, mock_attempts = ? WHERE id IN ("
                " SELECT c.id FROM chapters c JOIN subjects s ON s.id = c.subject_id"
                " WHERE s.user_id = ? AND lower(s.name) = lower(?) AND lower(c.name) = lower(?))",
                (accuracy, total_asked, user_id, row["subject"], row["chapter"]))
    return this_test


def _minutes_by_chapter(user_id, status, from_date, to_date):
    rows = fetch_all(
        "SELECT ss.chapter_id, c.name AS chapter_name, s.name AS subject_name, SUM(ss.duration_min) AS minutes "
        "FROM study_schedules ss JOIN subjects s ON s.id = ss.subject_id "
        "LEFT JOIN chapters c ON c.id = ss.chapter_id "
        "WHERE ss.user_id = ? AND ss.status = ? AND ss.session_date BETWEEN ? AND ? "
        "GROUP BY ss.chapter_id", (user_id, status, from_date.isoformat(), to_date.isoformat()))
    return {r["chapter_id"]: r for r in rows}


def build_change_summary(user_id, test_accuracy=None, window_days=7, today=None):
    """Compare the current (pending) timetable with the proposed one for the next
    `window_days` days and explain each significant change in plain language."""
    from datetime import timedelta
    today = today or date.today()
    end = today + timedelta(days=window_days - 1)
    current = _minutes_by_chapter(user_id, "pending", today, end)
    proposed = _minutes_by_chapter(user_id, "proposed", today, end)
    priorities = {c["id"]: c for c in chapter_priorities(user_id, today)}
    test_accuracy = test_accuracy or {}

    changes = []
    for chapter_id in set(current) | set(proposed):
        if chapter_id is None:
            continue
        before = current.get(chapter_id, {}).get("minutes", 0) or 0
        after = proposed.get(chapter_id, {}).get("minutes", 0) or 0
        diff = after - before
        if abs(diff) < 15:
            continue
        info = proposed.get(chapter_id) or current.get(chapter_id)
        chapter = priorities.get(chapter_id, {})
        acc = test_accuracy.get((info["subject_name"], info["chapter_name"]))
        if acc is None:
            acc = chapter.get("mock_accuracy")

        if diff > 0:
            if acc is not None and acc < WEAK_ACCURACY_THRESHOLD:
                reason = f"your recent mock test accuracy was {acc:.0f}%"
            elif chapter.get("days_left") is not None and chapter["days_left"] <= 7:
                reason = f"the exam is only {chapter['days_left']} day(s) away"
            elif chapter.get("remaining", 0) >= 0.5:
                reason = f"{chapter['remaining'] * 100:.0f}% of this chapter is still unfinished"
            else:
                reason = "its priority score increased relative to your other chapters"
            text = (f"{diff:.0f} additional minutes have been recommended for {info['chapter_name']} "
                    f"({info['subject_name']}) because {reason}.")
        else:
            if acc is not None and acc >= 75:
                reason = f"you scored {acc:.0f}% in this chapter"
            else:
                reason = "other chapters now have a higher priority"
            text = (f"{abs(diff):.0f} fewer minutes are planned for {info['chapter_name']} "
                    f"({info['subject_name']}) because {reason}.")
        changes.append({"chapter_id": chapter_id, "chapter": info["chapter_name"], "subject": info["subject_name"],
                        "before_min": before, "after_min": after, "change_min": diff,
                        "score": chapter.get("score"), "explanation": text})
    changes.sort(key=lambda c: c["change_min"], reverse=True)
    return changes


def propose_revised_schedule(user_id, test_id=None):
    """Steps 2-6 of the adaptive loop. Returns (number_of_proposed_sessions, change_list)."""
    from services import scheduler
    test_accuracy = update_chapter_performance(user_id, test_id) if test_id else {}
    discard_proposal(user_id)
    sessions = scheduler.generate_and_save(user_id, status="proposed")
    changes = build_change_summary(user_id, test_accuracy)
    return len(sessions), changes


def has_pending_proposal(user_id):
    rows = fetch_all("SELECT id FROM study_schedules WHERE user_id = ? AND status = 'proposed' LIMIT 1", (user_id,))
    return bool(rows)


def accept_proposal(user_id):
    """Replace future pending sessions with the proposal. Completed and missed sessions are never touched."""
    today = date.today().isoformat()
    with transaction() as conn:
        conn.execute("DELETE FROM study_schedules WHERE user_id = ? AND status = 'pending' AND session_date >= ?",
                     (user_id, today))
        conn.execute("UPDATE study_schedules SET status = 'pending' WHERE user_id = ? AND status = 'proposed'",
                     (user_id,))


def discard_proposal(user_id):
    execute("DELETE FROM study_schedules WHERE user_id = ? AND status = 'proposed'", (user_id,))
