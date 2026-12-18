"""
PrepPilot - Intelligent Exam Preparation & Adaptive Study Planner
Run with:  streamlit run app.py
"""

import os

import streamlit as st

from database.db_manager import BASE_DIR, init_db
from services import authentication, exam_engine, scheduler
from services.subject_service import get_settings
from views import (analytics, dashboard, mock_exam, question_bank, revision, settings, setup, study_materials,
                   study_planner, subjects, timer)
from views.components import PAGES, flash_messages

st.set_page_config(page_title="PrepPilot", page_icon="📘", layout="wide")


@st.cache_resource
def setup_database():
    """Runs once per server start: creates tables on the first run."""
    init_db()
    return True


def load_css():
    with open(os.path.join(BASE_DIR, "assets", "styles.css"), encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def auth_page():
    left, centre, right = st.columns([1, 1.4, 1])
    with centre:
        st.markdown("<p class='pp-brand'>Prep<span>Pilot</span></p>"
                    "<p class='pp-sub'>Intelligent exam preparation and adaptive study planning</p>",
                    unsafe_allow_html=True)
        login_tab, register_tab = st.tabs(["Log in", "Create account"])

        with login_tab:
            with st.form("login_form"):
                email = st.text_input("Email address")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Log in", type="primary", width="stretch")
            if submitted:
                try:
                    user = authentication.login_user(email, password)
                    st.session_state["user_id"] = user["id"]
                    st.session_state["nav"] = "Dashboard"
                    st.rerun()
                except authentication.AuthError as error:
                    st.error(str(error))

        with register_tab:
            with st.form("register_form", clear_on_submit=False):
                full_name = st.text_input("Full name")
                email = st.text_input("Email address", key="reg_email")
                col1, col2 = st.columns(2)
                password = col1.text_input("Password", type="password", key="reg_pw",
                                           help="At least 8 characters with a letter and a number.")
                confirm = col2.text_input("Confirm password", type="password")
                course = col1.text_input("Course or degree", placeholder="e.g. MBA, B.Tech CSE, BBA, LLB, B.Com")
                semester = col2.number_input("Current semester", min_value=1, max_value=12, value=1, step=1)
                st.caption("Next you will choose your subjects, exam dates and study routine.")
                submitted = st.form_submit_button("Create account", type="primary", width="stretch")
            if submitted:
                try:
                    user_id = authentication.register_user(full_name, email, password, confirm, course, semester)
                    st.session_state["user_id"] = user_id
                    st.session_state["nav"] = "Dashboard"
                    st.rerun()
                except authentication.AuthError as error:
                    st.error(str(error))


def logout():
    for key in list(st.session_state.keys()):
        del st.session_state[key]


VIEWS = {
    "Dashboard": dashboard.render,
    "Study Planner": study_planner.render,
    "Subjects & Syllabus": subjects.render,
    "Mock Exams": mock_exam.render,
    "Question Bank": question_bank.render,
    "Performance Analytics": analytics.render,
    "Revision Centre": revision.render,
    "Study Timer": timer.render,
    "Study Materials": study_materials.render,
    "Settings": settings.render,
}


def main():
    setup_database()
    load_css()

    user_id = st.session_state.get("user_id")
    user = authentication.get_user(user_id) if user_id else None
    if not user:
        st.session_state.pop("user_id", None)
        auth_page()
        return

    # Housekeeping on every page load
    exam_engine.abandon_expired_tests(user["id"])
    scheduler.mark_missed_sessions(user["id"])

    # First login (or setup started again from Settings): show the setup wizard
    if not get_settings(user["id"])["setup_done"]:
        with st.sidebar:
            st.markdown("<p class='pp-brand'>Prep<span>Pilot</span></p>"
                        f"<p class='pp-sub'>{user['full_name']} · setting up</p>", unsafe_allow_html=True)
            st.button("Logout", on_click=logout, width="stretch")
        flash_messages()
        setup.render(user)
        return

    with st.sidebar:
        st.markdown("<p class='pp-brand'>Prep<span>Pilot</span></p>"
                    f"<p class='pp-sub'>{user['full_name']} · {user['course']} · Sem {user['semester']}</p>",
                    unsafe_allow_html=True)
        if "pending_nav" in st.session_state:
            st.session_state["nav"] = st.session_state.pop("pending_nav")
        if st.session_state.get("nav") not in PAGES:
            st.session_state["nav"] = "Dashboard"
        st.radio("Navigation", PAGES, key="nav", label_visibility="collapsed")
        st.divider()
        st.button("Logout", on_click=logout, width="stretch")

    flash_messages()
    active_test = exam_engine.get_active_test(user["id"])
    if active_test and st.session_state["nav"] != "Mock Exams":
        minutes_left = exam_engine.seconds_remaining(active_test) // 60
        st.warning(f"You have a test in progress ({active_test['title']}) with about {minutes_left} minute(s) "
                   "left. The timer keeps running - open Mock Exams to continue.")
    VIEWS[st.session_state["nav"]](user)


main()
