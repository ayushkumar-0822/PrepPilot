"""Dashboard: personalised overview built entirely from the student's own data."""

from datetime import date, timedelta
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from services import adaptive_engine, exam_engine, scheduler, study_service
from services import subject_service as ss
from views.components import badge, days_badge, empty_state, flash, metric_card, nav_button, style_figure


def phase_of(days_left):
    """Which stage of preparation a subject is in, based on days until its exam."""
    if days_left < 0:
        return "Exam over"
    if days_left == 0:
        return "Exam today"
    if days_left <= scheduler.FINAL_REVISION_DAYS:
        return "Final revision"
    if days_left <= scheduler.REVISION_WINDOW_DAYS:
        return "Revision"
    return "Study"


def _to_date(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return pd.Timestamp(value).date()


def _exam_editor(uid, subjects):
    """Editable table: change days left, the exam date or the priority directly on the dashboard."""
    st.subheader("Your exams")
    st.caption("Change **Days left** or **Exam date** (and priority) right here, then press Save. "
               "Your study plan is rebuilt automatically; completed sessions are kept.")
    original = pd.DataFrame([{
        "id": s["id"], "Subject": s["name"], "Days left": int(s["days_left"]),
        "Exam date": date.fromisoformat(s["exam_date"]), "Priority": s["priority"],
        "Phase": phase_of(s["days_left"]), "Syllabus done %": round(s["completion_pct"]),
    } for s in subjects])
    version = st.session_state.get("dash_exam_version", 0)
    edited = st.data_editor(
        original, key=f"dash_exam_editor_{version}", hide_index=True, width="stretch",
        disabled=["id", "Subject", "Phase", "Syllabus done %"],
        column_config={
            "id": None,
            "Days left": st.column_config.NumberColumn(min_value=0, max_value=730, step=1,
                                                       help="Days from today until the exam"),
            "Exam date": st.column_config.DateColumn(format="DD MMM YYYY", min_value=date.today()),
            "Priority": st.column_config.SelectboxColumn(options=ss.PRIORITIES, required=True),
            "Phase": st.column_config.TextColumn(help="Study → Revision (last 7 days) → Final revision (last 2 days)"),
        })
    c1, c2, _ = st.columns([1, 1, 3])
    if c1.button("Save exam changes", type="primary", key="dash_exam_save"):
        changed = 0
        for (_, before), (_, after) in zip(original.iterrows(), edited.iterrows()):
            new_date = None
            if int(after["Days left"]) != int(before["Days left"]):
                new_date = date.today() + timedelta(days=int(after["Days left"]))
            elif _to_date(after["Exam date"]) and _to_date(after["Exam date"]) != before["Exam date"]:
                new_date = _to_date(after["Exam date"])
            if new_date:
                ss.set_exam_date(uid, int(before["id"]), new_date)
                changed += 1
            if after["Priority"] != before["Priority"]:
                subject = ss.get_subject(uid, int(before["id"]))
                ss.update_subject(uid, subject["id"], subject["name"], date.fromisoformat(subject["exam_date"]),
                                  subject["total_marks"], subject["exam_duration_min"], after["Priority"],
                                  subject["difficulty"], subject["target_marks"])
                changed += 1
        if changed:
            plan = scheduler.regenerate_schedule(uid)
            flash("success", f"Saved. Your study plan was rebuilt ({len(plan)} upcoming sessions).")
        else:
            flash("info", "Nothing changed.")
        st.session_state["dash_exam_version"] = version + 1
        st.rerun()
    if c2.button("Undo edits", key="dash_exam_undo"):
        st.session_state["dash_exam_version"] = version + 1
        st.rerun()


def render(user):
    uid = user["id"]
    first_name = user["full_name"].split()[0]
    hour = pd.Timestamp.now().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    st.title(f"{greeting}, {first_name}")
    st.caption(date.today().strftime("%A, %d %B %Y"))

    subjects = ss.get_subjects(uid)
    if not subjects:
        st.info("You have no subjects yet. Choose your subjects and exam dates to get your study plan.")
        c1, c2, _ = st.columns([1, 1, 2])
        if c1.button("Set up my subjects", type="primary"):
            ss.set_setup_done(uid, False)
            st.session_state["setup_step"] = 1
            st.rerun()
        with c2:
            nav_button("Open Subjects & Syllabus", "Subjects & Syllabus", "dash_add_subjects")
        return

    upcoming = [s for s in subjects if s["days_left"] >= 0]
    next_exam = min(upcoming, key=lambda s: s["days_left"]) if upcoming else None
    avg_score = exam_engine.average_score(uid)
    tests_taken = len(exam_engine.get_test_history(uid))

    # ---- Key metrics ---------------------------------------------------
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        if next_exam:
            metric_card("Next exam", f"{next_exam['days_left']} days", next_exam["name"])
        else:
            metric_card("Next exam", "—", "No upcoming exams")
    with m2:
        metric_card("Syllabus completed", f"{ss.overall_completion(uid):.0f}%", f"{len(subjects)} subjects")
    with m3:
        metric_card("Average mock score", f"{avg_score:.0f}%" if avg_score is not None else "—",
                    f"{tests_taken} test(s) taken")
    with m4:
        metric_card("Total study hours", f"{study_service.total_study_hours(uid):g} h", "timer + planner")
    with m5:
        streak = study_service.study_streak(uid)
        metric_card("Study streak", f"{streak} day{'s' if streak != 1 else ''}", "consecutive study days")

    _exam_editor(uid, subjects)

    # ---- Today's schedule + attention list --------------------------------
    left, right = st.columns([1.5, 1])
    with left:
        st.subheader("Today's study schedule")
        today_sessions = scheduler.get_schedule(uid, date.today(), date.today())
        if not today_sessions:
            empty_state("Nothing scheduled for today.")
        for s in today_sessions:
            c1, c2 = st.columns([4, 1])
            colour = {"completed": "green", "missed": "red"}.get(s["status"], "indigo")
            c1.markdown(f"**{s['start_time']}–{s['end_time']}** · {escape(s['subject_name'])} — "
                        f"{escape(s['chapter_name'] or '')} {badge(s['session_type'], 'grey')}"
                        f"{badge(s['status'], colour)}", unsafe_allow_html=True)
            if s["status"] == "pending" and c2.button("Done", key=f"dash_done_{s['id']}"):
                scheduler.complete_session(uid, s["id"])
                flash("success", f"Logged {s['duration_min']} minutes.")
                st.rerun()
        q1, q2, q3 = st.columns(3)
        with q1:
            nav_button("Open study planner", "Study Planner", "dash_nav_planner", width="stretch")
        with q2:
            nav_button("Take a mock test", "Mock Exams", "dash_nav_mock", width="stretch", type="primary")
        with q3:
            nav_button("Start study timer", "Study Timer", "dash_nav_timer", width="stretch")

    with right:
        st.subheader("Needs immediate attention")
        priorities = adaptive_engine.chapter_priorities(uid)
        attention = [c for c in priorities if c["score"] >= 0.5 or
                     (c["mock_accuracy"] is not None and c["mock_accuracy"] < adaptive_engine.WEAK_ACCURACY_THRESHOLD)
                     or c["days_left"] <= 7][:5]
        if not attention:
            empty_state("No urgent chapters right now.")
        for c in attention:
            reasons = []
            if c["mock_accuracy"] is not None and c["mock_accuracy"] < adaptive_engine.WEAK_ACCURACY_THRESHOLD:
                reasons.append(badge(f"accuracy {c['mock_accuracy']:.0f}%", "red"))
            if c["days_left"] <= 7:
                reasons.append(badge(f"exam in {c['days_left']}d", "red"))
            if c["completion_pct"] < 50:
                reasons.append(badge(f"{c['completion_pct']:.0f}% done", "amber"))
            st.markdown(f"<div class='pp-card' style='padding:10px 14px'><b>{escape(c['name'])}</b>"
                        f"<br><span class='pp-muted'>{escape(c['subject_name'])} · priority {c['score']:.2f}</span>"
                        f"<br>{''.join(reasons)}</div>", unsafe_allow_html=True)

    # ---- Charts ---------------------------------------------------------
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Weekly study activity")
        start = date.today() - timedelta(days=6)
        daily = study_service.daily_study_minutes(uid, start, date.today())
        df = pd.DataFrame({"Day": [date.fromisoformat(d).strftime("%a %d") for d in daily],
                           "Hours": [m / 60 for m in daily.values()]})
        if df["Hours"].sum() == 0:
            empty_state("No study time logged in the last 7 days. Complete a planner session or use the study timer.")
        else:
            fig = px.bar(df, x="Day", y="Hours")
            fig.update_traces(marker_color="#4F46E5")
            st.plotly_chart(style_figure(fig, 280), theme=None)

    with right:
        st.subheader("Subject progress")
        for s in subjects:
            st.markdown(f"**{escape(s['name'])}** {days_badge(s['days_left'])}"
                        f"<span class='pp-muted'> {s['completion_pct']:.0f}% complete"
                        + (f" · mock avg {s['avg_accuracy']:.0f}%" if s["avg_accuracy"] is not None else "")
                        + "</span>", unsafe_allow_html=True)
            st.progress(min(1.0, s["completion_pct"] / 100))
