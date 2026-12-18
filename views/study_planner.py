"""Study Planner page: daily/weekly timetable, completing, rescheduling, missed sessions, availability."""

from datetime import date, time, timedelta
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from services import adaptive_engine, scheduler
from services import subject_service as ss
from views.components import badge, empty_state, flash, status_badge, style_figure


def show_proposal_panel(user, key_prefix="planner"):
    """Shown after a mock test when a revised timetable is waiting for a decision."""
    if not adaptive_engine.has_pending_proposal(user["id"]):
        return
    with st.container(border=True):
        st.subheader("Revised timetable recommended")
        st.write("Your latest mock test changed your chapter priorities. Here is how the next 7 days would change:")
        changes = adaptive_engine.build_change_summary(user["id"])
        if changes:
            for c in changes:
                marker = "▲" if c["change_min"] > 0 else "▼"
                st.markdown(f"{marker} {c['explanation']}")
        else:
            st.write("The overall time per chapter stays about the same; only the order of sessions changes.")
        col1, col2, _ = st.columns([1.3, 1.3, 3])
        if col1.button("Accept revised schedule", type="primary", key=f"{key_prefix}_accept"):
            adaptive_engine.accept_proposal(user["id"])
            flash("success", "Revised timetable accepted. Completed sessions were not changed.")
            st.rerun()
        if col2.button("Keep my current schedule", key=f"{key_prefix}_keep"):
            adaptive_engine.discard_proposal(user["id"])
            flash("info", "Kept your existing timetable.")
            st.rerun()


def _session_row(user, s, allow_actions=True, key_prefix=""):
    with st.container(border=True):
        left, right = st.columns([4, 2])
        chapter = s["chapter_name"] or "General"
        type_badge = badge("Revision", "amber") if s["session_type"] == "revision" else badge("Study", "indigo")
        left.markdown(
            f"**{s['start_time']}–{s['end_time']}** · {escape(s['subject_name'])} — {escape(chapter)}<br>"
            f"{type_badge}{status_badge(s['status'])} <span class='pp-muted'>{s['duration_min']} min</span><br>"
            f"<span class='pp-muted'>{escape(s['reason'] or '')}</span>",
            unsafe_allow_html=True)
        if not allow_actions or s["status"] == "completed":
            return
        with right:
            if s["status"] == "pending" and s["session_date"] <= date.today().isoformat():
                update = st.checkbox("Update chapter progress", value=True, key=f"{key_prefix}upd_{s['id']}")
                if st.button("Mark completed", key=f"{key_prefix}done_{s['id']}", type="primary"):
                    try:
                        scheduler.complete_session(user["id"], s["id"], update_progress=update)
                        flash("success", f"Logged {s['duration_min']} minutes of {s['subject_name']}.")
                        st.rerun()
                    except scheduler.ScheduleError as e:
                        st.error(str(e))
            with st.popover("Reschedule"):
                exam = date.fromisoformat(s["exam_date"])
                latest = exam - timedelta(days=1)
                if latest < date.today():
                    st.write("This exam is today or over, so the session cannot be moved.")
                else:
                    default_day = max(date.today(), min(date.fromisoformat(s["session_date"]), latest))
                    new_day = st.date_input("New date", value=default_day, min_value=date.today(),
                                            max_value=latest, key=f"{key_prefix}rd_{s['id']}")
                    h, m = map(int, s["start_time"].split(":"))
                    new_time = st.time_input("Start time", value=time(h, m), step=900,
                                             key=f"{key_prefix}rt_{s['id']}")
                    if st.button("Move session", key=f"{key_prefix}rb_{s['id']}"):
                        try:
                            scheduler.reschedule_session(user["id"], s["id"], new_day, new_time)
                            flash("success", "Session moved.")
                            st.rerun()
                        except scheduler.ScheduleError as e:
                            st.error(str(e))
                if st.button("Remove session", key=f"{key_prefix}rm_{s['id']}"):
                    scheduler.delete_session(user["id"], s["id"])
                    flash("info", "Session removed.")
                    st.rerun()


def _today_tab(user, settings):
    today = date.today()
    sessions = scheduler.get_schedule(user["id"], today, today)
    available = ss.available_minutes_on(settings, today)
    planned = sum(s["duration_min"] for s in sessions)
    st.caption(f"{today.strftime('%A, %d %B %Y')} · available {available / 60:g} h · planned {planned / 60:.1f} h")
    if not sessions:
        if available == 0:
            empty_state("Today is a rest day (or you set 0 hours of availability), so no sessions are planned.")
        else:
            empty_state("No sessions planned for today. Regenerate your timetable to fill it.")
    for s in sessions:
        _session_row(user, s, key_prefix="t_")


def _week_tab(user, settings):
    today = date.today()
    week_start = st.date_input("Week starting", value=today - timedelta(days=today.weekday()), key="week_start")
    week_end = week_start + timedelta(days=6)
    sessions = scheduler.get_schedule(user["id"], week_start, week_end)
    if not sessions:
        empty_state("No sessions in this week.")
        return

    day_labels = [(week_start + timedelta(days=i)).strftime("%a %d") for i in range(7)]
    df = pd.DataFrame(sessions)
    df["Day"] = pd.to_datetime(df["session_date"]).dt.strftime("%a %d")
    df = df.groupby(["Day", "subject_name"], as_index=False)["duration_min"].sum()
    # Add empty days so all seven days appear on the chart
    missing = [d for d in day_labels if d not in set(df["Day"])]
    if missing:
        df = pd.concat([df, pd.DataFrame({"Day": missing, "subject_name": df["subject_name"].iloc[0],
                                          "duration_min": 0})], ignore_index=True)
    df["Hours"] = df["duration_min"] / 60
    fig = px.bar(df, x="Day", y="Hours", color="subject_name", title="Planned hours per day",
                 category_orders={"Day": day_labels}, labels={"subject_name": "Subject", "Day": ""})
    st.plotly_chart(style_figure(fig, 300), theme=None)

    cols = st.columns(7)
    for i in range(7):
        day = week_start + timedelta(days=i)
        day_sessions = [s for s in sessions if s["session_date"] == day.isoformat()]
        with cols[i]:
            st.markdown(f"**{day.strftime('%a')}**<br><span class='pp-muted'>{day.strftime('%d %b')} · "
                        f"{ss.available_minutes_on(settings, day) / 60:g} h free</span>", unsafe_allow_html=True)
            if not day_sessions:
                st.markdown("<span class='pp-muted'>—</span>", unsafe_allow_html=True)
            for s in day_sessions:
                colour = {"completed": "green", "missed": "red"}.get(s["status"],
                                                                      "amber" if s["session_type"] == "revision"
                                                                      else "indigo")
                st.markdown(f"<div class='pp-card' style='padding:8px 10px'>"
                            f"<span class='pp-muted'>{s['start_time']}</span><br>"
                            f"<b>{escape(s['subject_name'])}</b><br>{escape(s['chapter_name'] or '')}<br>"
                            f"{badge(s['status'] if s['status'] != 'pending' else s['session_type'], colour)}"
                            f"</div>", unsafe_allow_html=True)

    with st.expander("Manage this week's sessions"):
        for s in sessions:
            if s["status"] != "completed":
                _session_row(user, s, key_prefix="w_")


def _missed_tab(user):
    missed = scheduler.get_missed_sessions(user["id"])
    if not missed:
        empty_state("No missed sessions. Well done!")
        return
    st.caption(f"{len(missed)} missed session(s), {sum(m['duration_min'] for m in missed) / 60:.1f} hours. "
               "Reschedule them below, or regenerate your timetable to spread the remaining work automatically.")
    for s in missed:
        st.markdown(f"**{date.fromisoformat(s['session_date']).strftime('%a %d %b')}**")
        _session_row(user, s, key_prefix="m_")


def availability_settings(user, settings, key_prefix="planner"):
    from views.forms import day_override_section, routine_form
    if routine_form(user, settings, key_prefix):
        st.rerun()
    st.divider()
    day_override_section(user, settings, key_prefix)


def render(user):
    st.title("Study Planner")
    settings = ss.get_settings(user["id"])
    subjects = ss.get_subjects(user["id"])
    if not subjects:
        empty_state("Add subjects and chapters first (Subjects & Syllabus page), then generate your timetable.")
        return

    show_proposal_panel(user)

    upcoming = scheduler.get_schedule(user["id"], date.today(), date.today() + timedelta(days=60), ("pending",))
    c1, c2, c3 = st.columns([1.4, 1, 3])
    if c1.button("Regenerate timetable", type="primary"):
        plan = scheduler.regenerate_schedule(user["id"])
        if plan:
            flash("success", f"Timetable regenerated: {len(plan)} sessions over the coming weeks. "
                             "Completed and missed sessions were kept as history.")
        else:
            flash("warning", "Nothing to schedule: every chapter is complete and revised, all exams have passed, "
                             "or you have no study time available.")
        st.rerun()
    c2.metric("Upcoming sessions", len(upcoming))
    hours_text = ("your own hours for each weekday" if settings["weekday_hours_map"]
                  else f"{settings['daily_hours']:g} h/day")
    c3.caption(f"Scheduling uses {hours_text}, {settings['session_minutes']}-min sessions, "
               f"{settings['break_minutes']}-min breaks, starting at {settings['start_time']}. "
               "Time is split between chapters by their priority score (exam urgency 30%, weakness 35%, "
               "remaining syllabus 20%, difficulty 15%).")

    tab_today, tab_week, tab_missed, tab_avail = st.tabs(["Today", "Weekly view", "Missed sessions",
                                                          "My study routine"])
    with tab_today:
        _today_tab(user, settings)
    with tab_week:
        _week_tab(user, settings)
    with tab_missed:
        _missed_tab(user)
    with tab_avail:
        availability_settings(user, settings)
