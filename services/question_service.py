"""
Question bank operations: add / edit / delete / filter questions and CSV import.

Every function takes user_id and every query includes "WHERE user_id = ?" so a
student can only see and change their own questions.
"""

import io
import os

import pandas as pd

from database.db_manager import BASE_DIR, execute, fetch_all, fetch_one, transaction

SAMPLE_CSV_PATH = os.path.join(BASE_DIR, "data", "sample_questions.csv")
SAMPLE_LABEL = "[Sample practice material] "

REQUIRED_COLUMNS = ["subject", "chapter", "question_text", "option_a", "option_b",
                    "option_c", "option_d", "correct_answer"]
OPTIONAL_COLUMNS = ["explanation", "difficulty", "marks"]
DIFFICULTIES = ["Easy", "Medium", "Hard"]
OPTION_LETTERS = ["A", "B", "C", "D"]


class QuestionError(Exception):
    pass


def validate_question(data):
    """Check one question dict. Returns a list of problems (empty = valid)."""
    problems = []
    for field in ["subject", "chapter", "question_text", "option_a", "option_b", "option_c", "option_d"]:
        if not str(data.get(field, "")).strip():
            problems.append(f"'{field}' is empty")
    if str(data.get("correct_option", "")).strip().upper() not in OPTION_LETTERS:
        problems.append("correct answer must be A, B, C or D")
    if data.get("difficulty", "Medium") not in DIFFICULTIES:
        problems.append("difficulty must be Easy, Medium or Hard")
    try:
        if float(data.get("marks", 1)) <= 0:
            problems.append("marks must be greater than 0")
    except (TypeError, ValueError):
        problems.append("marks must be a number")
    options = [str(data.get(f"option_{x}", "")).strip().lower() for x in "abcd"]
    if all(options) and len(set(options)) < 4:
        problems.append("the four options must be different")
    return problems


def add_question(user_id, data, is_sample=False):
    problems = validate_question(data)
    if problems:
        raise QuestionError("; ".join(problems))
    new_id, _ = execute(
        "INSERT INTO questions (user_id, subject, chapter, question_text, option_a, option_b, option_c, "
        "option_d, correct_option, explanation, difficulty, marks, is_sample) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, data["subject"].strip(), data["chapter"].strip(), data["question_text"].strip(),
         data["option_a"].strip(), data["option_b"].strip(), data["option_c"].strip(), data["option_d"].strip(),
         data["correct_option"].strip().upper(), str(data.get("explanation", "")).strip(),
         data.get("difficulty", "Medium"), float(data.get("marks", 1)), 1 if is_sample else 0),
    )
    return new_id


def update_question(user_id, question_id, data):
    problems = validate_question(data)
    if problems:
        raise QuestionError("; ".join(problems))
    _, count = execute(
        "UPDATE questions SET subject=?, chapter=?, question_text=?, option_a=?, option_b=?, option_c=?, "
        "option_d=?, correct_option=?, explanation=?, difficulty=?, marks=? WHERE id=? AND user_id=?",
        (data["subject"].strip(), data["chapter"].strip(), data["question_text"].strip(),
         data["option_a"].strip(), data["option_b"].strip(), data["option_c"].strip(), data["option_d"].strip(),
         data["correct_option"].strip().upper(), str(data.get("explanation", "")).strip(),
         data.get("difficulty", "Medium"), float(data.get("marks", 1)), question_id, user_id),
    )
    if count == 0:
        raise QuestionError("Question not found.")


def delete_question(user_id, question_id):
    execute("DELETE FROM questions WHERE id = ? AND user_id = ?", (question_id, user_id))


def get_question(user_id, question_id):
    return fetch_one("SELECT * FROM questions WHERE id = ? AND user_id = ?", (question_id, user_id))


def get_questions(user_id, subject=None, chapters=None, difficulty=None, search_text=None):
    sql = "SELECT * FROM questions WHERE user_id = ?"
    params = [user_id]
    if subject:
        sql += " AND subject = ?"
        params.append(subject)
    if chapters:
        sql += " AND chapter IN (%s)" % ",".join("?" * len(chapters))
        params.extend(chapters)
    if difficulty and difficulty != "Mixed":
        sql += " AND difficulty = ?"
        params.append(difficulty)
    if search_text:
        sql += " AND question_text LIKE ?"
        params.append(f"%{search_text}%")
    sql += " ORDER BY subject, chapter, id"
    return fetch_all(sql, params)


def get_question_subjects(user_id):
    rows = fetch_all("SELECT DISTINCT subject FROM questions WHERE user_id = ? ORDER BY subject", (user_id,))
    return [r["subject"] for r in rows]


def get_question_chapters(user_id, subject):
    rows = fetch_all("SELECT DISTINCT chapter FROM questions WHERE user_id = ? AND subject = ? ORDER BY chapter",
                     (user_id, subject))
    return [r["chapter"] for r in rows]


def count_questions(user_id):
    row = fetch_one("SELECT COUNT(*) AS n FROM questions WHERE user_id = ?", (user_id,))
    return row["n"]


# ---------------------------------------------------------------------------
# CSV import / export
# ---------------------------------------------------------------------------
def parse_csv(file_bytes):
    """
    Read and validate an uploaded CSV.
    Returns (valid_rows, errors) where errors is a list of "Row N: problem" strings.
    Raises QuestionError if the file itself is unusable (wrong columns, not a CSV).
    """
    try:
        df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:  # pandas raises several different error types
        raise QuestionError(f"Could not read the file as CSV ({exc}).")

    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise QuestionError("Missing required column(s): " + ", ".join(missing))
    if df.empty:
        raise QuestionError("The CSV file has no question rows.")

    valid_rows, errors = [], []
    for index, row in df.iterrows():
        data = {c: str(row.get(c, "")).strip() for c in REQUIRED_COLUMNS + OPTIONAL_COLUMNS}
        data["correct_option"] = data.pop("correct_answer").upper()
        data["difficulty"] = (data.get("difficulty") or "Medium").capitalize()
        data["marks"] = data.get("marks") or "1"
        problems = validate_question(data)
        if problems:
            errors.append(f"Row {index + 2}: " + "; ".join(problems))  # +2 = header row + 1-based
        else:
            data["marks"] = float(data["marks"])
            valid_rows.append(data)
    return valid_rows, errors


def import_questions(user_id, rows, is_sample=False):
    """Insert already-validated rows in one transaction. Returns number inserted."""
    with transaction() as conn:
        for data in rows:
            explanation = data.get("explanation", "")
            if is_sample and not explanation.startswith(SAMPLE_LABEL):
                explanation = SAMPLE_LABEL + explanation
            conn.execute(
                "INSERT INTO questions (user_id, subject, chapter, question_text, option_a, option_b, option_c, "
                "option_d, correct_option, explanation, difficulty, marks, is_sample) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, data["subject"], data["chapter"], data["question_text"], data["option_a"],
                 data["option_b"], data["option_c"], data["option_d"], data["correct_option"],
                 explanation, data["difficulty"], float(data["marks"]), 1 if is_sample else 0),
            )
    return len(rows)


def load_sample_question_bank(user_id):
    """Copy the bundled sample questions into this user's bank (skipped if already loaded)."""
    already = fetch_one("SELECT COUNT(*) AS n FROM questions WHERE user_id = ? AND is_sample = 1", (user_id,))
    if already["n"] > 0:
        return 0
    with open(SAMPLE_CSV_PATH, "rb") as f:
        rows, errors = parse_csv(f.read())
    if errors:
        raise QuestionError("Sample question file is invalid: " + errors[0])
    return import_questions(user_id, rows, is_sample=True)


def delete_sample_questions(user_id):
    """Remove the bundled sample questions (past test results keep their own copies)."""
    _, count = execute("DELETE FROM questions WHERE user_id = ? AND is_sample = 1", (user_id,))
    return count


def csv_template_bytes():
    example = pd.DataFrame([{
        "subject": "Financial Management",
        "chapter": "Capital Budgeting",
        "question_text": "Which technique ignores the time value of money?",
        "option_a": "Net present value",
        "option_b": "Traditional payback period",
        "option_c": "Internal rate of return",
        "option_d": "Profitability index",
        "correct_answer": "B",
        "explanation": "Payback adds undiscounted cash flows.",
        "difficulty": "Easy",
        "marks": 1,
    }])
    return example.to_csv(index=False).encode("utf-8")


def export_questions_csv(user_id):
    rows = get_questions(user_id)
    df = pd.DataFrame(rows)
    if df.empty:
        return csv_template_bytes()
    df = df.rename(columns={"correct_option": "correct_answer"})
    return df[REQUIRED_COLUMNS + OPTIONAL_COLUMNS].to_csv(index=False).encode("utf-8")
