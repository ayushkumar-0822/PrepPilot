"""Tests for the study planner and the adaptive priority engine."""

from collections import defaultdict
from datetime import date, datetime, timedelta

import pytest

from services import adaptive_engine, scheduler
from services import subject_service as ss


def _settings(**overrides):
    base = {"daily_hours": 3, "preferred_time": "Morning", "session_minutes": 50, "break_minutes": 10,
            "rest_days_list": [], "overrides": {}}
    base.update(overrides)
    return base


def _chapter(cid, exam_in_days, completion=0, difficulty=3, accuracy=None, hours=5, subject="Maths",
             start=date(2027, 1, 1)):
    return {"id": cid, "subject_id": 1, "name": f"Chapter {cid}", "subject_name": subject,
            "exam_date": (start + timedelta(days=exam_in_days)).isoformat(), "est_hours": hours,
            "difficulty": difficulty, "completion_pct": completion, "revision_status": "Not revised",
            "mock_accuracy": accuracy, "subject_priority": "Medium", "subject_difficulty": "Medium"}


START = date(2027, 1, 1)
EARLY = datetime(2027, 1, 1, 6, 0)


# ---- Priority formula ------------------------------------------------------
def test_priority_score_formula():
    assert adaptive_engine.priority_score(1, 1, 1, 1) == 1.0
    assert adaptive_engine.priority_score(0, 0, 0, 0) == 0.0
    assert adaptive_engine.priority_score(0.5, 0.6, 0.5, 0.25) == pytest.approx(
        0.5 * 0.30 + 0.6 * 0.35 + 0.5 * 0.20 + 0.25 * 0.15)


def test_factor_normalisation():
    assert adaptive_engine.normalize_urgency(1) == 1.0
    assert adaptive_engine.normalize_urgency(60) == 0.0
    assert adaptive_engine.normalize_urgency(200) == 0.0
    assert adaptive_engine.normalize_urgency(0) is None          # exam today / passed
    assert adaptive_engine.normalize_weakness(None) == adaptive_engine.NEUTRAL_WEAKNESS
    assert adaptive_engine.normalize_weakness(40) == 0.6
    assert adaptive_engine.normalize_remaining(25) == 0.75
    assert adaptive_engine.normalize_difficulty(1) == 0.0
    assert adaptive_engine.normalize_difficulty(5) == 1.0


def test_lower_accuracy_gives_higher_priority():
    weak = adaptive_engine.score_chapter(_chapter(1, 20, accuracy=40), START)
    strong = adaptive_engine.score_chapter(_chapter(2, 20, accuracy=85), START)
    unknown = adaptive_engine.score_chapter(_chapter(3, 20, accuracy=None), START)
    assert weak["score"] > unknown["score"] > strong["score"]


# ---- Schedule validity -------------------------------------------------------
def test_never_exceeds_daily_availability():
    chapters = [_chapter(i, 15 + i, hours=10) for i in range(1, 6)]
    plan = scheduler.build_plan(chapters, _settings(daily_hours=2.5), START, now=EARLY)
    per_day = defaultdict(int)
    for s in plan:
        per_day[s["session_date"]] += s["duration_min"]
    assert plan and max(per_day.values()) <= 150


def test_no_sessions_on_or_after_exam_date():
    chapters = [_chapter(1, 5, hours=20), _chapter(2, 12, hours=20)]
    plan = scheduler.build_plan(chapters, _settings(), START, now=EARLY)
    for s in plan:
        exam = date.fromisoformat(chapters[s["chapter_id"] - 1]["exam_date"])
        assert date.fromisoformat(s["session_date"]) < exam


def test_exam_already_passed_is_not_scheduled():
    chapters = [_chapter(1, -3), _chapter(2, 10)]
    plan = scheduler.build_plan(chapters, _settings(), START, now=EARLY)
    assert all(s["chapter_id"] == 2 for s in plan)


def test_rest_days_and_zero_hour_days_are_empty():
    chapters = [_chapter(1, 20, hours=30)]
    sunday = 6
    zero_day = (START + timedelta(days=3)).isoformat()
    plan = scheduler.build_plan(chapters, _settings(rest_days_list=[sunday], overrides={zero_day: 0}), START,
                                now=EARLY)
    days = {s["session_date"] for s in plan}
    assert zero_day not in days
    assert all(date.fromisoformat(d).weekday() != sunday for d in days)


def test_no_available_time_gives_empty_plan():
    plan = scheduler.build_plan([_chapter(1, 10)], _settings(daily_hours=0), START, now=EARLY)
    assert plan == []


def test_sessions_have_breaks_and_do_not_overlap():
    plan = scheduler.build_plan([_chapter(i, 30, hours=8) for i in range(1, 4)], _settings(daily_hours=4),
                                START, now=EARLY)
    by_day = defaultdict(list)
    for s in plan:
        by_day[s["session_date"]].append(s)
    for sessions in by_day.values():
        for a, b in zip(sessions, sessions[1:]):
            end_a = int(a["end_time"][:2]) * 60 + int(a["end_time"][3:])
            start_b = int(b["start_time"][:2]) * 60 + int(b["start_time"][3:])
            assert start_b - end_a >= 10


def test_revision_is_planned_before_exam():
    plan = scheduler.build_plan([_chapter(1, 10, hours=3)], _settings(), START, now=EARLY)
    final_days = [s for s in plan if (date.fromisoformat(_chapter(1, 10)["exam_date"])
                                      - date.fromisoformat(s["session_date"])).days <= 2]
    assert final_days and all(s["session_type"] == "revision" for s in final_days)


def test_weaker_chapter_gets_more_time():
    chapters = [_chapter(1, 20, accuracy=40, hours=6), _chapter(2, 20, accuracy=85, hours=6)]
    plan = scheduler.build_plan(chapters, _settings(daily_hours=2), START, now=EARLY)
    first_week = [s for s in plan if s["session_date"] < (START + timedelta(days=7)).isoformat()]
    minutes = defaultdict(int)
    for s in first_week:
        minutes[s["chapter_id"]] += s["duration_min"]
    assert minutes[1] > minutes[2]


# ---- Database-backed planner -------------------------------------------------
def test_generate_complete_and_regenerate_keeps_history(demo_user):
    plan = scheduler.generate_and_save(demo_user)
    assert plan
    today_or_next = scheduler.get_schedule(demo_user, date.today(), date.today() + timedelta(days=3))
    first = today_or_next[0]
    if first["session_date"] == date.today().isoformat():
        scheduler.complete_session(demo_user, first["id"])
        scheduler.regenerate_schedule(demo_user)
        counts = scheduler.session_counts(demo_user)
        assert counts.get("completed") == 1
        with pytest.raises(scheduler.ScheduleError):
            scheduler.complete_session(demo_user, first["id"])


def test_reschedule_rules(demo_user):
    scheduler.generate_and_save(demo_user)
    session = scheduler.get_schedule(demo_user, date.today(), date.today() + timedelta(days=5))[0]
    with pytest.raises(scheduler.ScheduleError):
        scheduler.reschedule_session(demo_user, session["id"], date.today() - timedelta(days=1),
                                     datetime.now().time())
    with pytest.raises(scheduler.ScheduleError):
        scheduler.reschedule_session(demo_user, session["id"], date.fromisoformat(session["exam_date"]),
                                     datetime.now().time())
    new_day = date.today() + timedelta(days=1)
    scheduler.reschedule_session(demo_user, session["id"], new_day, datetime(2027, 1, 1, 8, 0).time())
    moved = [s for s in scheduler.get_schedule(demo_user, new_day, new_day) if s["id"] == session["id"]]
    assert moved and moved[0]["start_time"] == "08:00"


def test_subject_and_chapter_crud(user_id):
    sid = ss.add_subject(user_id, "Economics", date.today() + timedelta(days=30), 100, 180, "High", "Hard", 70)
    with pytest.raises(ss.SubjectError):
        ss.add_subject(user_id, "economics", date.today() + timedelta(days=30), 100, 180, "High", "Hard", 70)
    cid = ss.add_chapter(user_id, sid, "Demand", 6, 3, 50)
    ss.update_chapter(user_id, cid, "Demand Analysis", 8, 4, 75, "In progress")
    chapter = ss.get_chapter(user_id, cid)
    assert chapter["name"] == "Demand Analysis" and chapter["completion_pct"] == 75
    ss.add_chapter(user_id, sid, "Supply", 8, 2, 25)
    subject = ss.get_subjects(user_id)[0]
    assert subject["completion_pct"] == pytest.approx(50.0)     # (8*75 + 8*25) / 16
    ss.delete_subject(user_id, sid)
    assert ss.get_subjects(user_id) == [] and ss.get_chapters(user_id) == []
