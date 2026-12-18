"""Settings page: profile, password, study preferences, demo data."""

import streamlit as st

from database.db_manager import fetch_one
from services import authentication, scheduler
from services import question_service as qs
from services import subject_service as ss
from views.components import flash
from views.forms import timers_and_tests_form
from views.study_planner import availability_settings


def render(user):
    st.title("Settings")
    tab_profile, tab_prefs, tab_timers, tab_data = st.tabs(["Profile & password", "Study routine",
                                                            "Timers & tests", "Data"])

    with tab_profile:
        with st.form("profile_form"):
            name = st.text_input("Full name", user["full_name"])
            st.text_input("Email address", user["email"], disabled=True)
            c1, c2 = st.columns(2)
            course = c1.text_input("Course or degree", user["course"] or "")
            semester = c2.number_input("Current semester", 1, 12, int(user["semester"] or 1))
            if st.form_submit_button("Save profile", type="primary"):
                try:
                    authentication.update_profile(user["id"], name, course, semester)
                    flash("success", "Profile updated.")
                    st.rerun()
                except authentication.AuthError as e:
                    st.error(str(e))

        with st.form("password_form", clear_on_submit=True):
            st.markdown("**Change password**")
            current = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password", help="At least 8 characters with a letter and a number.")
            confirm = st.text_input("Confirm new password", type="password")
            if st.form_submit_button("Change password"):
                try:
                    authentication.change_password(user["id"], current, new, confirm)
                    st.success("Password changed.")
                except authentication.AuthError as e:
                    st.error(str(e))

    with tab_prefs:
        availability_settings(user, ss.get_settings(user["id"]), key_prefix="settings")

    with tab_timers:
        if timers_and_tests_form(user, ss.get_settings(user["id"]), "settings"):
            st.rerun()

    with tab_data:
        uid = user["id"]
        counts = fetch_one(
            "SELECT (SELECT COUNT(*) FROM subjects WHERE user_id = ?) AS subjects, "
            "(SELECT COUNT(*) FROM questions WHERE user_id = ?) AS questions, "
            "(SELECT COUNT(*) FROM mock_tests WHERE user_id = ? AND status = 'submitted') AS tests, "
            "(SELECT COUNT(*) FROM study_sessions WHERE user_id = ?) AS sessions, "
            "(SELECT COUNT(*) FROM study_materials WHERE user_id = ?) AS materials", (uid,) * 5)
        cols = st.columns(5)
        for col, (label, key) in zip(cols, [("Subjects", "subjects"), ("Questions", "questions"),
                                            ("Tests taken", "tests"), ("Study logs", "sessions"),
                                            ("Materials", "materials")]):
            col.metric(label, counts[key])

        st.markdown("#### Setup wizard")
        st.caption("Go through the step-by-step setup again to re-enter your routine, timers and subjects.")
        if st.button("Run setup again"):
            ss.set_setup_done(uid, False)
            st.session_state["setup_step"] = 0
            st.rerun()

        st.markdown("#### Demo content")
        has_demo = bool(ss.demo_subject_ids(uid))
        has_samples = any(q["is_sample"] for q in qs.get_questions(uid))
        c1, c2 = st.columns(2)
        with c1:
            st.caption("Remove the demo subjects (Financial Management, Business Law, Cost Accounting) "
                       "and their planned sessions. Your own subjects and test history are kept.")
            include_q = st.checkbox("Also remove the sample questions", value=True, disabled=not has_samples)
            if st.button("Remove demo data", disabled=not (has_demo or has_samples)):
                subjects_removed, questions_removed = ss.remove_demo_data(uid, include_q and has_samples)
                scheduler.regenerate_schedule(uid)
                flash("success", f"Removed {subjects_removed} demo subject(s) and {questions_removed} sample "
                                 "question(s).")
                st.rerun()
        with c2:
            st.caption("Add the demo content back, e.g. to try the app.")
            if st.button("Add demo subjects"):
                created = ss.load_demo_subjects(uid)
                if created:
                    scheduler.regenerate_schedule(uid)
                flash("success" if created else "info",
                      f"Added {created} demo subject(s)." if created else "The demo subjects already exist.")
                st.rerun()
            if st.button("Load sample question bank"):
                n = qs.load_sample_question_bank(uid)
                flash("success" if n else "info", f"Loaded {n} sample questions." if n else
                      "The sample question bank is already loaded.")
                st.rerun()

        st.markdown("#### Start completely fresh")
        st.caption("Deletes ALL your subjects, questions, tests, study logs, flashcards and materials, and resets "
                   "your settings. Your account and password stay. This cannot be undone.")
        confirm = st.text_input("Type RESET to confirm", key="reset_confirm")
        if st.button("Erase all my data", disabled=confirm.strip() != "RESET"):
            ss.reset_all_data(uid)
            for key in [k for k in st.session_state if k not in ("user_id",)]:
                del st.session_state[key]
            st.session_state["setup_step"] = 0
            st.rerun()
        st.caption("All data is stored locally in data/preppilot.db and stays after you restart the app.")
