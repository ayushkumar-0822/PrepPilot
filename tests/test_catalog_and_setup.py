"""Tests for the course subject library, saving library subjects, demo detection and exam-date editing."""

import os
from datetime import date, timedelta

import pandas as pd
import pytest

from services import catalog, scheduler
from services import subject_service as ss


def test_every_course_subject_has_chapters():
    for course, subjects in catalog.COURSES.items():
        assert subjects, course
        for subject in subjects:
            chapters = catalog.chapters_for(subject)
            assert chapters, f"{course}: {subject} has no chapters"
            assert all(h > 0 and 1 <= d <= 5 for _, h, d in chapters)
    for required in ("MBA", "BBA", "B.Com", "LLB / BA LLB", "B.Tech - Computer Science"):
        assert required in catalog.COURSES


def test_sample_question_chapters_are_in_the_library():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    questions = pd.read_csv(os.path.join(root, "data", "sample_questions.csv"))
    for subject, chapters in questions.groupby("subject")["chapter"].unique().items():
        library = {c[0] for c in catalog.chapters_for(subject)}
        assert set(chapters) <= library, subject


@pytest.mark.parametrize("typed, expected", [
    ("mba", "MBA"), ("B.Com (Hons)", "B.Com"), ("BA LLB", "LLB / BA LLB"), ("BBA", "BBA"),
    ("B.Tech CSE", "B.Tech - Computer Science"), ("BE Mechanical", "B.Tech - Mechanical"), ("BCA", "BCA"),
    ("Bachelor of Commerce", "B.Com"), ("BA", "BA"), ("", catalog.OTHER_COURSE),
])
def test_course_guessing(typed, expected):
    assert catalog.guess_course(typed) == expected


def test_add_library_subject_with_chapters(user_id):
    chapters = [(n, h, d, 0) for n, h, d in catalog.chapters_for("Marketing Management")]
    sid = ss.add_subject_with_chapters(user_id, "Marketing Management", date.today() + timedelta(days=20),
                                       100, 180, "High", "Medium", 70, chapters)
    assert len(ss.get_chapters(user_id, sid)) == len(chapters)
    with pytest.raises(ss.SubjectError):                       # same subject twice
        ss.add_subject_with_chapters(user_id, "marketing management", date.today() + timedelta(days=20),
                                     100, 180, "High", "Medium", 70, chapters)
    with pytest.raises(ss.SubjectError):                       # duplicate chapter -> nothing saved
        ss.add_subject_with_chapters(user_id, "HRM", date.today() + timedelta(days=20), 100, 180, "High",
                                     "Medium", 70, [("Unit 1", 4, 3, 0), ("unit 1", 4, 3, 0)])
    assert [s["name"] for s in ss.get_subjects(user_id)] == ["Marketing Management"]


def test_library_subject_is_not_mistaken_for_demo(user_id):
    ss.load_demo_subjects(user_id)
    assert len(ss.demo_subject_ids(user_id)) == 3
    ss.remove_demo_data(user_id, include_sample_questions=False)
    chapters = [(n, h, d, 0) for n, h, d in catalog.chapters_for("Financial Management")]
    ss.add_subject_with_chapters(user_id, "Financial Management", date.today() + timedelta(days=15), 100, 180,
                                 "High", "Hard", 60, chapters)
    assert ss.demo_subject_ids(user_id) == []                  # same name, but the student's own subject
    assert ss.remove_demo_data(user_id, include_sample_questions=False) == (0, 0)


def test_editing_exam_date_moves_the_plan(user_id):
    chapters = [("Unit 1", 10, 3, 0), ("Unit 2", 10, 3, 0)]
    sid = ss.add_subject_with_chapters(user_id, "Economics", date.today() + timedelta(days=30), 100, 180,
                                       "Medium", "Medium", 60, chapters)
    scheduler.regenerate_schedule(user_id)
    new_exam = date.today() + timedelta(days=5)
    ss.set_exam_date(user_id, sid, new_exam)
    plan = scheduler.regenerate_schedule(user_id)
    assert plan and all(date.fromisoformat(s["session_date"]) < new_exam for s in plan)
    assert ss.get_subjects(user_id)[0]["days_left"] == 5
