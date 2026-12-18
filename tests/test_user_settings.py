"""Tests for values the student sets themselves: routine, timers, tests, flashcards, demo removal and reset."""

import sqlite3
from datetime import date, datetime, time, timedelta

import pytest

from database.db_manager import fetch_one, init_db
from services import exam_engine as ex
from services import question_service as qs
from services import revision_service as rs
from services import scheduler
from services import subject_service as ss


def test_old_database_is_upgraded_without_losing_data(tmp_path, monkeypatch):
    """A database made by the first version (no new settings columns) is upgraded in place."""
    db_file = tmp_path / "old.db"
    conn = sqlite3.connect(db_file)
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, salt TEXT NOT NULL, course TEXT, semester INTEGER,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
        CREATE TABLE user_settings (user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            daily_hours REAL NOT NULL DEFAULT 4, preferred_time TEXT NOT NULL DEFAULT 'Morning',
            session_minutes INTEGER NOT NULL DEFAULT 50, break_minutes INTEGER NOT NULL DEFAULT 10,
            rest_days TEXT NOT NULL DEFAULT '', day_overrides TEXT NOT NULL DEFAULT '{}',
            pomodoro_study_min INTEGER NOT NULL DEFAULT 25, pomodoro_break_min INTEGER NOT NULL DEFAULT 5);
        INSERT INTO users (full_name, email, password_hash, salt) VALUES ('Old User', 'old@x.com', 'h', 's');
        INSERT INTO user_settings (user_id, daily_hours, preferred_time) VALUES (1, 6, 'Evening');
    """)
    conn.commit()
    conn.close()
    monkeypatch.setenv("PREPPILOT_DB", str(db_file))
    init_db()
    settings = ss.get_settings(1)
    assert settings["daily_hours"] == 6                 # old value kept
    assert settings["start_time"] == "18:00"            # "Evening" became an exact time
    assert settings["negative_fraction"] == 0.25 and settings["setup_done"] == 0
    init_db()                                           # running again is harmless


def test_own_routine_start_time_and_weekday_hours(user_id):
    ss.update_study_preferences(user_id, 2, time(7, 30), 45, 15, rest_days=[6],
                                weekday_hours={5: 5, 0: 1})
    settings = ss.get_settings(user_id)
    assert settings["start_time"] == "07:30"
    monday = date(2027, 1, 4)
    assert ss.available_minutes_on(settings, monday) == 60                       # Monday: 1 h
    assert ss.available_minutes_on(settings, monday + timedelta(days=1)) == 120  # Tuesday: normal 2 h
    assert ss.available_minutes_on(settings, monday + timedelta(days=5)) == 300  # Saturday: 5 h
    assert ss.available_minutes_on(settings, monday + timedelta(days=6)) == 0    # Sunday: rest day

    sid = ss.add_subject(user_id, "Economics", monday + timedelta(days=20), 100, 180, "High", "Hard", 70)
    ss.add_chapter(user_id, sid, "Demand", 20, 3, 0)
    plan = scheduler.build_plan(scheduler.planning_chapters(user_id), settings, monday,
                                now=datetime(2027, 1, 4, 6, 0))
    first_tuesday = [s for s in plan if s["session_date"] == (monday + timedelta(days=1)).isoformat()]
    assert first_tuesday[0]["start_time"] == "07:30"
    assert first_tuesday[1]["start_time"] == "08:30"     # 45 min session + 15 min break
    with pytest.raises(ss.SubjectError):
        ss.update_study_preferences(user_id, 2, "25:99", 45, 15, [])


def test_own_flashcard_intervals(user_id):
    ss.update_flashcard_settings(user_id, 2, 5, 14)
    card = rs.create_flashcard(user_id, "Q", "A")
    today = date(2027, 1, 1)
    assert rs.rate_flashcard(user_id, card, "Difficult", today) == today + timedelta(days=2)
    assert rs.rate_flashcard(user_id, card, "Easy", today) == today + timedelta(days=14)
    with pytest.raises(ss.SubjectError):
        ss.update_flashcard_settings(user_id, 5, 3, 7)    # difficult must not be longer than medium


def test_own_negative_marking_fraction(user_id):
    questions = ex.select_questions(user_id, 2, subject="Business Law")
    test_id = ex.create_test(user_id, questions, "Custom practice", "Half negative", 5, negative_marking=True,
                             negative_fraction=0.5)
    answer = fetch_one("SELECT correct_option, marks FROM mock_test_answers WHERE mock_test_id = ? AND q_order = 1",
                       (test_id,))
    ex.save_answer(user_id, test_id, 1, "A" if answer["correct_option"] != "A" else "B")
    ex.submit_test(user_id, test_id, run_adaptive=False)
    assert ex.get_test(user_id, test_id)["marks_obtained"] == -answer["marks"] * 0.5
    with pytest.raises(ss.SubjectError):
        ss.update_exam_settings(user_id, 1.5, 10, 0)


def test_remove_demo_data_keeps_own_subjects(user_id):
    ss.load_demo_subjects(user_id)
    own = ss.add_subject(user_id, "My Own Subject", date.today() + timedelta(days=30), 100, 180, "High", "Hard", 60)
    subjects_removed, questions_removed = ss.remove_demo_data(user_id)
    assert subjects_removed == 3 and questions_removed == 62
    assert [s["id"] for s in ss.get_subjects(user_id)] == [own]
    assert qs.count_questions(user_id) == 0


def test_reset_all_data(user_id):
    ss.load_demo_subjects(user_id)
    ss.update_pomodoro_settings(user_id, 50, 10)
    ss.set_setup_done(user_id)
    ss.reset_all_data(user_id)
    assert ss.get_subjects(user_id) == [] and qs.count_questions(user_id) == 0
    settings = ss.get_settings(user_id)
    assert settings["pomodoro_study_min"] == 25 and settings["setup_done"] == 0
