"""
Pomodoro-style study timer.

No sleeping loops: we store the moment the current phase ends (end_ts). The
display is a fragment that re-runs every second and shows end_ts - now. Pausing
stores the remaining seconds; resuming sets a new end_ts.
When a study phase finishes its full duration is logged once (a "logged" flag
prevents double logging), total study hours update, and a break begins.
"""

import time
from datetime import date

import pandas as pd
import streamlit as st

from services import study_service
from services import subject_service as ss
from views.components import empty_state, flash


def _state(settings):
    if "pomo" not in st.session_state:
        st.session_state["pomo"] = {
            "phase": "study", "running": False, "end_ts": None,
            "phase_total": settings["pomodoro_study_min"] * 60,
            "remaining": settings["pomodoro_study_min"] * 60,
            "logged": False, "subject_id": None, "chapter_id": None, "cycles": 0,
        }
    return st.session_state["pomo"]


def _remaining(p):
    if p["running"]:
        return max(0, int(round(p["end_ts"] - time.time())))
    return int(p["remaining"])


def _log_study(user_id, p, minutes):
    if p["logged"] or minutes < 1:
        return False
    study_service.log_study_session(user_id, minutes, subject_id=p["subject_id"], chapter_id=p["chapter_id"],
                                    source="timer")
    p["logged"] = True
    return True


def _start_phase(p, phase, minutes, running):
    p.update(phase=phase, phase_total=minutes * 60, remaining=minutes * 60, logged=False, running=running,
             end_ts=time.time() + minutes * 60 if running else None)


def _complete_phase(user_id, p, settings):
    """Called once when the countdown reaches zero."""
    if p["phase"] == "study":
        _log_study(user_id, p, p["phase_total"] / 60)
        p["cycles"] += 1
        flash("success", f"Study session complete - {p['phase_total'] // 60} minutes logged. Time for a break!")
        _start_phase(p, "break", settings["pomodoro_break_min"], running=True)
    else:
        flash("info", "Break over. Start your next study session when you are ready.")
        _start_phase(p, "study", settings["pomodoro_study_min"], running=False)


@st.fragment(run_every=1)
def _clock(user_id, settings):
    p = st.session_state["pomo"]
    remaining = _remaining(p)
    if p["running"] and remaining <= 0:
        _complete_phase(user_id, p, settings)
        st.rerun()
        return
    label = "Study session" if p["phase"] == "study" else "Break"
    state = "running" if p["running"] else "paused" if remaining < p["phase_total"] else "ready"
    st.markdown(f"<div class='pp-card'><div class='pp-metric-label' style='text-align:center'>{label} · {state}</div>"
                f"<div class='pp-timer'>{remaining // 60:02d}:{remaining % 60:02d}</div></div>",
                unsafe_allow_html=True)
    st.progress(1 - remaining / p["phase_total"] if p["phase_total"] else 0.0)


def render(user):
    uid = user["id"]
    st.title("Study Timer")
    settings = ss.get_settings(uid)
    p = _state(settings)

    left, right = st.columns([1.3, 1])
    with left:
        subjects = ss.get_subjects(uid)
        subject_map = {"General study (no subject)": None} | {s["name"]: s["id"] for s in subjects}
        current = next((name for name, sid in subject_map.items() if sid == p["subject_id"]),
                       "General study (no subject)")
        c1, c2 = st.columns(2)
        subject_name = c1.selectbox("Subject", list(subject_map), index=list(subject_map).index(current),
                                    disabled=p["running"] and p["phase"] == "study")
        p["subject_id"] = subject_map[subject_name]
        chapters = ss.get_chapters(uid, p["subject_id"]) if p["subject_id"] else []
        chapter_map = {"Any chapter": None} | {c["name"]: c["id"] for c in chapters}
        chapter_name = c2.selectbox("Chapter", list(chapter_map),
                                    disabled=not chapters or (p["running"] and p["phase"] == "study"))
        p["chapter_id"] = chapter_map.get(chapter_name)

        _clock(uid, settings)

        b1, b2, b3, b4 = st.columns(4)
        if not p["running"]:
            if b1.button("Start" if _remaining(p) == p["phase_total"] else "Resume", type="primary", width="stretch"):
                p["end_ts"] = time.time() + p["remaining"]
                p["running"] = True
                st.rerun()
        elif b1.button("Pause", width="stretch"):
            p["remaining"] = _remaining(p)
            p["running"] = False
            st.rerun()
        if b2.button("Reset", width="stretch"):
            _start_phase(p, "study", settings["pomodoro_study_min"], running=False)
            st.rerun()
        elapsed_min = (p["phase_total"] - _remaining(p)) / 60
        if p["phase"] == "study":
            if b3.button("Finish & log", width="stretch", disabled=elapsed_min < 1,
                         help="End this session early and log the minutes studied so far"):
                minutes = round(elapsed_min, 1)
                if _log_study(uid, p, minutes):
                    flash("success", f"Logged {minutes:g} minutes.")
                _start_phase(p, "break", settings["pomodoro_break_min"], running=True)
                st.rerun()
        elif b3.button("Skip break", width="stretch"):
            _start_phase(p, "study", settings["pomodoro_study_min"], running=False)
            st.rerun()
        st.caption(f"Completed study sessions this visit: {p['cycles']}. The timer keeps counting if you open "
                   "another page; come back here to log the finished session.")

    with right:
        st.markdown("**Timer settings**")
        with st.form("pomo_settings"):
            study_min = st.number_input("Study session (minutes)", 1, 180, int(settings["pomodoro_study_min"]))
            break_min = st.number_input("Break (minutes)", 1, 60, int(settings["pomodoro_break_min"]))
            if st.form_submit_button("Save timer settings", disabled=p["running"]):
                try:
                    ss.update_pomodoro_settings(uid, study_min, break_min)
                    st.session_state.pop("pomo", None)
                    flash("success", "Timer settings saved.")
                    st.rerun()
                except ss.SubjectError as e:
                    st.error(str(e))

        st.metric("Total study hours", f"{study_service.total_study_hours(uid):g} h")
        today_minutes = study_service.daily_study_minutes(uid, date.today(), date.today())[date.today().isoformat()]
        st.metric("Studied today", f"{today_minutes / 60:.1f} h")

        with st.expander("Log study time manually"):
            with st.form("manual_log", clear_on_submit=True):
                day = st.date_input("Date", value=date.today(), max_value=date.today())
                minutes = st.number_input("Minutes studied", 5, 600, 30, 5)
                subject = st.selectbox("Subject", list(subject_map), key="manual_subject")
                if st.form_submit_button("Log time"):
                    study_service.log_study_session(uid, minutes, subject_id=subject_map[subject], source="manual",
                                                    session_date=day, start_time="")
                    flash("success", f"Logged {minutes} minutes.")
                    st.rerun()

    st.markdown("#### Recent study sessions")
    recent = study_service.recent_sessions(uid, 10)
    if not recent:
        empty_state("No study sessions logged yet.")
    else:
        st.dataframe(pd.DataFrame([{"Date": r["session_date"], "Start": r["start_time"] or "—",
                                    "Subject": r["subject_name"] or "General",
                                    "Minutes": r["duration_min"], "Source": r["source"].capitalize()}
                                   for r in recent]), hide_index=True, width="stretch")
