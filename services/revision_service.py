"""
Smart revision centre: revision items, bookmarks, flashcards with simple spaced repetition.

Spaced repetition rule (default values - each student can change them in Settings):
    Difficult -> show again in 1 day
    Medium    -> show again in 3 days
    Easy      -> show again in 7 days
"""

from datetime import date, timedelta

from database.db_manager import execute, fetch_all, fetch_one

RATING_INTERVALS = {"Difficult": 1, "Medium": 3, "Easy": 7}   # defaults


def rating_intervals(user_id):
    """The student's own repeat intervals in days."""
    row = fetch_one("SELECT fc_difficult_days, fc_medium_days, fc_easy_days FROM user_settings WHERE user_id = ?",
                    (user_id,))
    if not row:
        return dict(RATING_INTERVALS)
    return {"Difficult": row["fc_difficult_days"], "Medium": row["fc_medium_days"], "Easy": row["fc_easy_days"]}
REVISION_CYCLE_DAYS = 7     # a revised chapter is due again after a week


class RevisionError(Exception):
    pass


# ---------------------------------------------------------------------------
# Revision items (incorrect / marked for review / bookmarked questions)
# ---------------------------------------------------------------------------
def get_items(user_id, item_type, include_resolved=False):
    sql = ("SELECT r.id AS item_id, r.item_type, r.created_at AS added_at, r.resolved, q.* "
           "FROM revision_items r JOIN questions q ON q.id = r.question_id "
           "WHERE r.user_id = ? AND q.user_id = ? AND r.item_type = ?")
    if not include_resolved:
        sql += " AND r.resolved = 0"
    return fetch_all(sql + " ORDER BY r.created_at DESC", (user_id, user_id, item_type))


def resolve_item(user_id, item_id):
    execute("UPDATE revision_items SET resolved = 1 WHERE id = ? AND user_id = ?", (item_id, user_id))


def add_bookmark(user_id, question_id):
    if not fetch_one("SELECT id FROM questions WHERE id = ? AND user_id = ?", (question_id, user_id)):
        raise RevisionError("Question not found.")
    execute("INSERT OR IGNORE INTO revision_items (user_id, question_id, item_type) VALUES (?, ?, 'bookmark')",
            (user_id, question_id))
    execute("UPDATE revision_items SET resolved = 0 WHERE user_id = ? AND question_id = ? AND item_type = 'bookmark'",
            (user_id, question_id))


def remove_bookmark(user_id, question_id):
    execute("DELETE FROM revision_items WHERE user_id = ? AND question_id = ? AND item_type = 'bookmark'",
            (user_id, question_id))


def bookmarked_ids(user_id):
    rows = fetch_all("SELECT question_id FROM revision_items WHERE user_id = ? AND item_type = 'bookmark' "
                     "AND resolved = 0", (user_id,))
    return {r["question_id"] for r in rows}


def incorrect_question_ids(user_id):
    rows = fetch_all("SELECT r.question_id FROM revision_items r JOIN questions q ON q.id = r.question_id "
                     "WHERE r.user_id = ? AND r.item_type = 'incorrect' AND r.resolved = 0", (user_id,))
    return [r["question_id"] for r in rows]


def chapters_due_for_revision(user_id, today=None):
    """Chapters that should be revised now, with the reason."""
    today = today or date.today()
    rows = fetch_all(
        "SELECT c.*, s.name AS subject_name, s.exam_date FROM chapters c JOIN subjects s ON s.id = c.subject_id "
        "WHERE s.user_id = ? AND s.exam_date > ? ORDER BY s.exam_date", (user_id, today.isoformat()))
    due = []
    for c in rows:
        days_left = (date.fromisoformat(c["exam_date"]) - today).days
        reason = None
        if c["revision_status"] == "Revised" and c["last_revised"]:
            since = (today - date.fromisoformat(c["last_revised"])).days
            if since >= REVISION_CYCLE_DAYS:
                reason = f"last revised {since} days ago"
        elif c["completion_pct"] >= 100:
            reason = "fully studied but not yet revised"
        elif days_left <= 7 and c["completion_pct"] >= 50:
            reason = f"exam in {days_left} days"
        if reason:
            due.append({**c, "reason": reason, "days_left": days_left})
    return due


# ---------------------------------------------------------------------------
# Flashcards
# ---------------------------------------------------------------------------
def create_flashcard(user_id, front, back, subject=None, chapter=None, question_id=None):
    if not front.strip() or not back.strip():
        raise RevisionError("Both the front and the back of the card are required.")
    if question_id and fetch_one("SELECT id FROM flashcards WHERE user_id = ? AND question_id = ?",
                                 (user_id, question_id)):
        raise RevisionError("A flashcard for this question already exists.")
    new_id, _ = execute(
        "INSERT INTO flashcards (user_id, question_id, subject, chapter, front, back, due_date) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, question_id, subject, chapter, front.strip(), back.strip(), date.today().isoformat()))
    return new_id


def flashcard_from_question(user_id, question_id):
    q = fetch_one("SELECT * FROM questions WHERE id = ? AND user_id = ?", (question_id, user_id))
    if not q:
        raise RevisionError("Question not found.")
    answer = q["option_" + q["correct_option"].lower()]
    return create_flashcard(user_id, q["question_text"], f"{q['correct_option']}. {answer}\n\n{q['explanation']}",
                            q["subject"], q["chapter"], question_id)


def get_due_flashcards(user_id, subject=None, today=None):
    today = today or date.today()
    sql = "SELECT * FROM flashcards WHERE user_id = ? AND due_date <= ?"
    params = [user_id, today.isoformat()]
    if subject:
        sql += " AND subject = ?"
        params.append(subject)
    return fetch_all(sql + " ORDER BY due_date, id", params)


def get_all_flashcards(user_id):
    return fetch_all("SELECT * FROM flashcards WHERE user_id = ? ORDER BY due_date, id", (user_id,))


def rate_flashcard(user_id, card_id, rating, today=None):
    intervals = rating_intervals(user_id)
    if rating not in intervals:
        raise RevisionError("Rating must be Easy, Medium or Difficult.")
    today = today or date.today()
    interval = intervals[rating]
    _, count = execute(
        "UPDATE flashcards SET interval_days = ?, due_date = ?, last_rating = ?, review_count = review_count + 1 "
        "WHERE id = ? AND user_id = ?",
        (interval, (today + timedelta(days=interval)).isoformat(), rating, card_id, user_id))
    if count == 0:
        raise RevisionError("Flashcard not found.")
    return today + timedelta(days=interval)


def delete_flashcard(user_id, card_id):
    execute("DELETE FROM flashcards WHERE id = ? AND user_id = ?", (card_id, user_id))
