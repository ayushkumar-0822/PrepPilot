"""Tests for mock examinations, scoring, the adaptive loop, CSV import and reports."""

import random
import subprocess
import sys
from datetime import datetime, timedelta

import pytest

from database.db_manager import fetch_all
from services import adaptive_engine, exam_engine as ex
from services import question_service as qs
from services import report_generator, revision_service as rs
from services.authentication import AuthError, get_user, login_user, register_user


def _answers(test_id):
    return fetch_all("SELECT q_order, correct_option, chapter FROM mock_test_answers WHERE mock_test_id = ? "
                     "ORDER BY q_order", (test_id,))


def _wrong(letter):
    return "A" if letter != "A" else "B"


# ---- Authentication ----------------------------------------------------------
def test_registration_and_login(db):
    uid = register_user("Asha Rao", "Asha@Example.com", "pass1234", "pass1234", "B.Com", 2)
    assert login_user("asha@example.com", "pass1234")["id"] == uid
    with pytest.raises(AuthError):
        login_user("asha@example.com", "wrongpass1")
    with pytest.raises(AuthError, match="already exists"):
        register_user("Asha R", "asha@example.com", "pass1234", "pass1234", "B.Com", 2)
    with pytest.raises(AuthError):
        register_user("Bob", "bob@example", "short", "different", "", 2)
    row = fetch_all("SELECT password_hash, salt FROM users WHERE id = ?", (uid,))[0]
    assert "pass1234" not in row["password_hash"] and len(row["salt"]) == 32


def test_users_cannot_see_each_others_data(user_id):
    other = register_user("Other", "other@example.com", "pass1234", "pass1234", "BBA", 1)
    test_id = ex.create_test(user_id, ex.select_questions(user_id, 3), "Custom practice", "Mine", 5)
    assert ex.get_test(other, test_id) is None
    with pytest.raises(ex.ExamError):
        ex.save_answer(other, test_id, 1, "A")
    own_question = qs.get_questions(user_id)[0]
    assert qs.get_question(other, own_question["id"]) is None


# ---- Test flow and scoring ---------------------------------------------------
def test_scoring_with_negative_marking():
    answers = [
        {"selected_option": "A", "correct_option": "A", "marks": 2},
        {"selected_option": "B", "correct_option": "A", "marks": 2},
        {"selected_option": None, "correct_option": "C", "marks": 1},
    ]
    _, with_neg = ex.score_answers(answers, negative_marking=True)
    assert with_neg["marks_obtained"] == 1.5 and with_neg["total_marks"] == 5
    assert with_neg["correct_count"] == 1 and with_neg["incorrect_count"] == 1 and with_neg["unattempted_count"] == 1
    assert with_neg["accuracy"] == 50.0 and with_neg["percentage"] == 30.0
    _, without = ex.score_answers(answers, negative_marking=False)
    assert without["marks_obtained"] == 2


def test_attempt_and_submit(demo_user):
    questions = ex.select_questions(demo_user, 6, subject="Financial Management", rng=random.Random(1))
    test_id = ex.create_test(demo_user, questions, "Subject-wise", "FM", 10, negative_marking=False)
    # Correct answers are not exposed while the test runs
    assert "correct_option" not in ex.get_questions_for_attempt(demo_user, test_id)[0]
    with pytest.raises(ex.ExamError):
        ex.create_test(demo_user, questions, "Subject-wise", "second", 10)   # only one active test
    rows = _answers(test_id)
    for r in rows[:4]:
        ex.save_answer(demo_user, test_id, r["q_order"], r["correct_option"])
    ex.save_answer(demo_user, test_id, rows[4]["q_order"], _wrong(rows[4]["correct_option"]))
    ex.set_review_flag(demo_user, test_id, rows[5]["q_order"], True)

    assert ex.submit_test(demo_user, test_id) is True
    assert ex.submit_test(demo_user, test_id) is False           # duplicate submission ignored
    result = ex.get_result(demo_user, test_id)["test"]
    assert (result["correct_count"], result["incorrect_count"], result["unattempted_count"]) == (4, 1, 1)
    assert result["accuracy"] == 80.0
    # Revision centre picked up the mistake and the review flag, and a flashcard was created
    assert len(rs.get_items(demo_user, "incorrect")) == 1
    assert len(rs.get_items(demo_user, "review")) == 1
    assert len(rs.get_due_flashcards(demo_user)) == 1
    with pytest.raises(ex.ExamError):
        ex.save_answer(demo_user, test_id, 1, "A")               # cannot change a submitted test


def test_timer_expiry_auto_submits(user_id):
    test_id = ex.create_test(user_id, ex.select_questions(user_id, 3), "Custom practice", "Timed", 1)
    ex.save_answer(user_id, test_id, 1, "A")
    later = datetime.now() + timedelta(minutes=2)
    with pytest.raises(ex.ExamError, match="Time is up"):
        ex.save_answer(user_id, test_id, 2, "B", now=later)
    assert ex.submit_if_expired(user_id, test_id, now=later) is True
    test = ex.get_test(user_id, test_id)
    assert test["status"] == "submitted" and test["auto_submitted"] == 1
    assert test["time_taken_sec"] == 60                          # capped at the deadline


def test_insufficient_questions(user_id):
    with pytest.raises(ex.InsufficientQuestionsError) as info:
        ex.select_questions(user_id, 500)
    assert info.value.available == qs.count_questions(user_id)
    fewer = ex.select_questions(user_id, 500, subject="Business Law", allow_fewer=True)
    assert len(fewer) == len(qs.get_questions(user_id, "Business Law"))


# ---- Adaptive loop -----------------------------------------------------------
def test_recommendations_after_mock_test(demo_user):
    from services import scheduler
    scheduler.generate_and_save(demo_user)
    questions = ex.select_questions(demo_user, 21, subject="Financial Management")
    test_id = ex.create_test(demo_user, questions, "Subject-wise", "FM full", 30)
    for r in _answers(test_id):
        wrong = r["chapter"] == "Working Capital Management"
        ex.save_answer(demo_user, test_id, r["q_order"], _wrong(r["correct_option"]) if wrong else r["correct_option"])
    ex.submit_test(demo_user, test_id)

    weak = {c["name"]: c["mock_accuracy"] for c in adaptive_engine.weak_chapters(demo_user)}
    assert weak == {"Working Capital Management": 0.0}
    assert adaptive_engine.has_pending_proposal(demo_user)
    changes = adaptive_engine.build_change_summary(demo_user)
    wcm = [c for c in changes if c["chapter"] == "Working Capital Management"]
    assert wcm and wcm[0]["change_min"] > 0 and "accuracy was 0%" in wcm[0]["explanation"]

    completed_before = scheduler.session_counts(demo_user).get("completed", 0)
    adaptive_engine.accept_proposal(demo_user)
    assert not adaptive_engine.has_pending_proposal(demo_user)
    assert scheduler.session_counts(demo_user).get("completed", 0) == completed_before


# ---- CSV import --------------------------------------------------------------
def test_import_valid_and_invalid_csv(user_id):
    good = qs.csv_template_bytes()
    rows, errors = qs.parse_csv(good)
    assert len(rows) == 1 and errors == []
    bad = (b"subject,chapter,question_text,option_a,option_b,option_c,option_d,correct_answer,difficulty\n"
           b"Maths,Algebra,2+2?,3,4,5,6,B,Easy\n"
           b"Maths,Algebra,,1,2,3,4,A,Easy\n"
           b"Maths,Algebra,Pick,1,2,3,4,E,Easy\n"
           b"Maths,Algebra,Same,1,1,3,4,A,Impossible\n")
    rows, errors = qs.parse_csv(bad)
    assert len(rows) == 1 and len(errors) == 3
    before = qs.count_questions(user_id)
    qs.import_questions(user_id, rows)
    assert qs.count_questions(user_id) == before + 1
    with pytest.raises(qs.QuestionError, match="Missing required column"):
        qs.parse_csv(b"name,age\nx,1\n")
    with pytest.raises(qs.QuestionError):
        qs.parse_csv(b"")


def test_sample_bank_is_valid_and_labelled(user_id):
    questions = qs.get_questions(user_id)
    assert len(questions) >= 60
    assert {q["subject"] for q in questions} == {"Financial Management", "Business Law", "Cost Accounting"}
    assert all(q["is_sample"] and q["explanation"].startswith(qs.SAMPLE_LABEL) for q in questions)
    assert qs.load_sample_question_bank(user_id) == 0           # not loaded twice


# ---- Reports and persistence -------------------------------------------------
def test_pdf_report(user_id):
    test_id = ex.create_test(user_id, ex.select_questions(user_id, 4), "Custom practice", "Report test", 5)
    ex.save_answer(user_id, test_id, 1, "A")
    ex.submit_test(user_id, test_id)
    pdf = report_generator.build_test_report(get_user(user_id), ex.get_result(user_id, test_id))
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000


def test_data_persists_after_restart(user_id, db):
    """A brand-new Python process (like restarting the app) can read the saved data."""
    code = ("import os, sys; sys.path.insert(0, os.getcwd()); "
            "from services.authentication import login_user; from services.question_service import count_questions; "
            "u = login_user('student@example.com', 'secret123'); print(count_questions(u['id']))")
    import os
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, "-c", code], cwd=project_root, capture_output=True, text=True,
                         env={**os.environ, "PREPPILOT_DB": str(db)})
    assert out.returncode == 0, out.stderr
    assert int(out.stdout.strip()) == qs.count_questions(user_id)
