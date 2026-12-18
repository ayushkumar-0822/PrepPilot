"""
Mock examination engine.

Key design decisions:
  * A test is created in the database with a fixed DEADLINE timestamp. The
    timer on screen is always "deadline - now", so Streamlit reruns or page
    refreshes can never reset it.
  * Every answer is saved to the database as soon as it is selected.
  * Answers sent after the deadline are rejected by the server-side check.
  * Correct answers are only read from the database during scoring/review,
    never while a test is in progress.
  * Submission uses "UPDATE ... WHERE status = 'in_progress'" inside a
    transaction, so a second submit (double click, auto-submit + manual
    submit) changes nothing.
"""

import random
from datetime import datetime, timedelta

from database.db_manager import execute, fetch_all, fetch_one, transaction

TEST_TYPES = ["Subject-wise", "Chapter-wise", "Full syllabus", "Custom practice", "Retake incorrect"]
NEGATIVE_FRACTION = 0.25      # default: 1/4 of the question's marks deducted (students can change it)


class ExamError(Exception):
    pass


class InsufficientQuestionsError(ExamError):
    def __init__(self, available, requested):
        self.available = available
        self.requested = requested
        super().__init__(f"Only {available} question(s) match your choices, but {requested} were requested.")


def _now():
    return datetime.now()


# ---------------------------------------------------------------------------
# Creating a test
# ---------------------------------------------------------------------------
def select_questions(user_id, num_questions, subject=None, chapters=None, difficulty=None,
                     question_ids=None, allow_fewer=False, rng=None):
    """Randomly pick questions that match the filters."""
    rng = rng or random
    sql = "SELECT * FROM questions WHERE user_id = ?"
    params = [user_id]
    if question_ids is not None:
        if not question_ids:
            raise InsufficientQuestionsError(0, num_questions)
        sql += " AND id IN (%s)" % ",".join("?" * len(question_ids))
        params += list(question_ids)
    if subject:
        sql += " AND subject = ?"
        params.append(subject)
    if chapters:
        sql += " AND chapter IN (%s)" % ",".join("?" * len(chapters))
        params += list(chapters)
    if difficulty and difficulty != "Mixed":
        sql += " AND difficulty = ?"
        params.append(difficulty)
    pool = fetch_all(sql, params)
    if num_questions <= 0:
        raise ExamError("Number of questions must be at least 1.")
    if len(pool) < num_questions:
        if not allow_fewer or not pool:
            raise InsufficientQuestionsError(len(pool), num_questions)
        num_questions = len(pool)
    return rng.sample(pool, num_questions)


def create_test(user_id, questions, test_type, title, duration_min, negative_marking=False,
                subject=None, chapters=None, difficulty=None, negative_fraction=NEGATIVE_FRACTION):
    if not questions:
        raise ExamError("A test needs at least one question.")
    if duration_min <= 0:
        raise ExamError("Duration must be at least 1 minute.")
    if not (0 < negative_fraction <= 1):
        raise ExamError("Negative marking must be more than 0 and at most the full marks.")
    if get_active_test(user_id):
        raise ExamError("You already have a test in progress. Submit it before starting another.")
    started = _now()
    deadline = started + timedelta(minutes=duration_min)
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO mock_tests (user_id, test_type, title, subject, chapters, difficulty, num_questions, "
            "duration_min, negative_marking, negative_fraction, started_at, deadline) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, test_type, title, subject, ", ".join(chapters) if chapters else None, difficulty,
             len(questions), int(duration_min), 1 if negative_marking else 0, float(negative_fraction),
             started.isoformat(timespec="seconds"), deadline.isoformat(timespec="seconds")))
        test_id = cursor.lastrowid
        for order, q in enumerate(questions, start=1):
            conn.execute(
                "INSERT INTO mock_test_answers (mock_test_id, question_id, q_order, subject, chapter, question_text, "
                "option_a, option_b, option_c, option_d, correct_option, explanation, marks) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (test_id, q["id"], order, q["subject"], q["chapter"], q["question_text"], q["option_a"],
                 q["option_b"], q["option_c"], q["option_d"], q["correct_option"], q["explanation"], q["marks"]))
    return test_id


# ---------------------------------------------------------------------------
# During the test
# ---------------------------------------------------------------------------
def get_test(user_id, test_id):
    return fetch_one("SELECT * FROM mock_tests WHERE id = ? AND user_id = ?", (test_id, user_id))


def get_active_test(user_id):
    return fetch_one("SELECT * FROM mock_tests WHERE user_id = ? AND status = 'in_progress' ORDER BY id DESC LIMIT 1",
                     (user_id,))


def seconds_remaining(test, now=None):
    now = now or _now()
    deadline = datetime.fromisoformat(test["deadline"])
    return max(0, int((deadline - now).total_seconds()))


def get_questions_for_attempt(user_id, test_id):
    """Questions for display while the test is running - WITHOUT correct answers or explanations."""
    test = get_test(user_id, test_id)
    if not test:
        raise ExamError("Test not found.")
    return fetch_all(
        "SELECT q_order, subject, chapter, question_text, option_a, option_b, option_c, option_d, marks, "
        "selected_option, marked_review FROM mock_test_answers WHERE mock_test_id = ? ORDER BY q_order", (test_id,))


def _check_can_answer(user_id, test_id, now=None):
    test = get_test(user_id, test_id)
    if not test:
        raise ExamError("Test not found.")
    if test["status"] != "in_progress":
        raise ExamError("This test has already been submitted.")
    if seconds_remaining(test, now) <= 0:
        raise ExamError("Time is up. The test will be submitted automatically.")
    return test


def save_answer(user_id, test_id, q_order, option, now=None):
    """option is 'A'-'D', or None to clear the answer."""
    _check_can_answer(user_id, test_id, now)
    if option is not None and option not in ("A", "B", "C", "D"):
        raise ExamError("Invalid option.")
    execute("UPDATE mock_test_answers SET selected_option = ? WHERE mock_test_id = ? AND q_order = ?",
            (option, test_id, q_order))


def set_review_flag(user_id, test_id, q_order, flagged, now=None):
    _check_can_answer(user_id, test_id, now)
    execute("UPDATE mock_test_answers SET marked_review = ? WHERE mock_test_id = ? AND q_order = ?",
            (1 if flagged else 0, test_id, q_order))


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def score_answers(answers, negative_marking, negative_fraction=NEGATIVE_FRACTION):
    """Pure scoring function. `answers` is a list of dicts with selected_option,
    correct_option and marks. Returns (per_answer_results, summary)."""
    results = []
    total = obtained = 0.0
    correct = incorrect = unattempted = 0
    for a in answers:
        total += a["marks"]
        if not a["selected_option"]:
            is_correct, awarded = None, 0.0
            unattempted += 1
        elif a["selected_option"] == a["correct_option"]:
            is_correct, awarded = 1, float(a["marks"])
            correct += 1
        else:
            is_correct = 0
            awarded = -round(a["marks"] * negative_fraction, 2) if negative_marking else 0.0
            incorrect += 1
        obtained += awarded
        results.append({**a, "is_correct": is_correct, "marks_awarded": awarded})
    attempted = correct + incorrect
    summary = {
        "total_marks": round(total, 2),
        "marks_obtained": round(obtained, 2),
        "percentage": round(100 * obtained / total, 1) if total else 0.0,
        "accuracy": round(100 * correct / attempted, 1) if attempted else 0.0,
        "correct_count": correct,
        "incorrect_count": incorrect,
        "unattempted_count": unattempted,
    }
    return results, summary


def submit_test(user_id, test_id, auto=False, now=None, run_adaptive=True):
    """Score and close the test. Returns True if this call submitted it,
    False if it had already been submitted (duplicate submission ignored).
    When run_adaptive is True the adaptive engine then proposes a revised timetable."""
    now = now or _now()
    with transaction() as conn:
        test = conn.execute("SELECT * FROM mock_tests WHERE id = ? AND user_id = ?", (test_id, user_id)).fetchone()
        if not test:
            raise ExamError("Test not found.")
        if test["status"] != "in_progress":
            return False
        # Claim the submission first - a second concurrent call will update 0 rows and stop here
        claimed = conn.execute("UPDATE mock_tests SET status = 'submitted' WHERE id = ? AND status = 'in_progress'",
                               (test_id,)).rowcount
        if claimed == 0:
            return False

        answers = [dict(r) for r in conn.execute(
            "SELECT * FROM mock_test_answers WHERE mock_test_id = ? ORDER BY q_order", (test_id,)).fetchall()]
        results, summary = score_answers(answers, bool(test["negative_marking"]), test["negative_fraction"])
        for r in results:
            conn.execute("UPDATE mock_test_answers SET is_correct = ?, marks_awarded = ? WHERE id = ?",
                         (r["is_correct"], r["marks_awarded"], r["id"]))

        started = datetime.fromisoformat(test["started_at"])
        deadline = datetime.fromisoformat(test["deadline"])
        finished = min(now, deadline)
        time_taken = max(0, int((finished - started).total_seconds()))
        conn.execute(
            "UPDATE mock_tests SET submitted_at = ?, auto_submitted = ?, total_marks = ?, marks_obtained = ?, "
            "percentage = ?, accuracy = ?, correct_count = ?, incorrect_count = ?, unattempted_count = ?, "
            "time_taken_sec = ? WHERE id = ?",
            (finished.isoformat(timespec="seconds"), 1 if auto else 0, summary["total_marks"],
             summary["marks_obtained"], summary["percentage"], summary["accuracy"], summary["correct_count"],
             summary["incorrect_count"], summary["unattempted_count"], time_taken, test_id))

        # Revision centre: incorrect answers and questions marked for review
        for r in results:
            if r["question_id"] is None:
                continue
            if r["is_correct"] == 0:
                conn.execute("INSERT OR IGNORE INTO revision_items (user_id, question_id, item_type, source_test_id) "
                             "VALUES (?, ?, 'incorrect', ?)", (user_id, r["question_id"], test_id))
                conn.execute("UPDATE revision_items SET resolved = 0 WHERE user_id = ? AND question_id = ? "
                             "AND item_type = 'incorrect'", (user_id, r["question_id"]))
                correct_text = r["option_" + r["correct_option"].lower()]
                conn.execute(
                    "INSERT OR IGNORE INTO flashcards (user_id, question_id, subject, chapter, front, back, due_date) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, r["question_id"], r["subject"], r["chapter"], r["question_text"],
                     f"{r['correct_option']}. {correct_text}\n\n{r['explanation']}", now.date().isoformat()))
            elif r["is_correct"] == 1:
                # Answering correctly in a later test resolves an earlier mistake
                conn.execute("UPDATE revision_items SET resolved = 1 WHERE user_id = ? AND question_id = ? "
                             "AND item_type = 'incorrect'", (user_id, r["question_id"]))
            if r["marked_review"]:
                conn.execute("INSERT OR IGNORE INTO revision_items (user_id, question_id, item_type, source_test_id) "
                             "VALUES (?, ?, 'review', ?)", (user_id, r["question_id"], test_id))
                conn.execute("UPDATE revision_items SET resolved = 0 WHERE user_id = ? AND question_id = ? "
                             "AND item_type = 'review'", (user_id, r["question_id"]))

    if run_adaptive:
        # Adaptive loop: update chapter performance and prepare a revised timetable proposal
        from services import adaptive_engine
        has_subjects = fetch_one("SELECT COUNT(*) AS n FROM subjects WHERE user_id = ?", (user_id,))["n"] > 0
        if has_subjects:
            adaptive_engine.propose_revised_schedule(user_id, test_id)
        else:
            adaptive_engine.update_chapter_performance(user_id, test_id)
    return True


def submit_if_expired(user_id, test_id, now=None):
    """Called on every page load - auto-submits a test whose deadline has passed."""
    test = get_test(user_id, test_id)
    if test and test["status"] == "in_progress" and seconds_remaining(test, now) <= 0:
        return submit_test(user_id, test_id, auto=True, now=now)
    return False


def abandon_expired_tests(user_id):
    """Auto-submit any of the user's tests whose time ran out while they were away."""
    for test in fetch_all("SELECT id FROM mock_tests WHERE user_id = ? AND status = 'in_progress'", (user_id,)):
        submit_if_expired(user_id, test["id"])


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
def get_result(user_id, test_id):
    test = get_test(user_id, test_id)
    if not test or test["status"] != "submitted":
        return None
    answers = fetch_all("SELECT * FROM mock_test_answers WHERE mock_test_id = ? ORDER BY q_order", (test_id,))
    chapter_rows = fetch_all(
        "SELECT subject, chapter, COUNT(*) AS questions, SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct, "
        "SUM(CASE WHEN is_correct = 0 THEN 1 ELSE 0 END) AS incorrect, "
        "SUM(CASE WHEN is_correct IS NULL THEN 1 ELSE 0 END) AS unattempted, "
        "SUM(marks) AS total_marks, SUM(marks_awarded) AS marks_obtained "
        "FROM mock_test_answers WHERE mock_test_id = ? GROUP BY subject, chapter ORDER BY subject, chapter",
        (test_id,))
    for row in chapter_rows:
        row["accuracy"] = round(100 * row["correct"] / row["questions"], 1)
    return {"test": test, "answers": answers, "chapters": chapter_rows}


def get_test_history(user_id, subject=None, start=None, end=None):
    sql = "SELECT * FROM mock_tests WHERE user_id = ? AND status = 'submitted'"
    params = [user_id]
    if subject:
        sql += " AND id IN (SELECT mock_test_id FROM mock_test_answers WHERE subject = ?)"
        params.append(subject)
    if start and end:
        sql += " AND date(submitted_at) BETWEEN ? AND ?"
        params += [start.isoformat(), end.isoformat()]
    return fetch_all(sql + " ORDER BY submitted_at DESC", params)


def average_score(user_id):
    row = fetch_one("SELECT AVG(percentage) AS avg FROM mock_tests WHERE user_id = ? AND status = 'submitted'",
                    (user_id,))
    return round(row["avg"], 1) if row["avg"] is not None else None


def delete_test(user_id, test_id):
    """Only unfinished tests can be discarded; submitted tests are permanent history."""
    test = get_test(user_id, test_id)
    if test and test["status"] == "in_progress":
        execute("DELETE FROM mock_tests WHERE id = ?", (test_id,))
