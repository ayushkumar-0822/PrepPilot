"""
Setup wizard, shown after sign-up (and for any account that has not finished setup).

The student goes through five steps:
  1. Your details         - name, course, semester
  2. Choose your subjects - from the course library (with editable chapters) or typed in manually
  3. Study routine        - hours, start time, session and break length, rest days
  4. Timers & tests       - Pomodoro, mock test defaults, negative marking, flashcard days
  5. Build your prep plan - the timetable is generated from exactly these values; revision is
                            scheduled automatically in the week before each exam
"""

from datetime import date, timedelta
from html import escape

import streamlit as st

from services import authentication, catalog
from services import question_service as qs
from services import scheduler
from services import subject_service as ss
from views.components import badge, empty_state, flash, navigate_to
from views.forms import (catalog_subject_picker, fraction_label, routine_form, subject_with_chapters_form,
                         timers_and_tests_form)

STEPS = ["Your details", "Choose subjects", "Study routine", "Timers & tests", "Build prep plan"]


def _go(step):
    st.session_state["setup_step"] = step


def _progress(step):
    st.progress((step + 1) / len(STEPS))
    st.caption("  →  ".join(f"**{i + 1}. {name}**" if i == step else f"{i + 1}. {name}"
                            for i, name in enumerate(STEPS)))


def _nav(step, can_continue=True, next_label="Next →", primary=True):
    c1, c2, _ = st.columns([1, 1.4, 3.6])
    if step > 0:
        c1.button("← Back", on_click=_go, args=(step - 1,), key=f"setup_back_{step}")
    if step < len(STEPS) - 1:
        c2.button(next_label, on_click=_go, args=(step + 1,), type="primary" if primary else "secondary",
                  disabled=not can_continue, key=f"setup_next_{step}")


# ---------------------------------------------------------------------------
# Step 1 - details
# ---------------------------------------------------------------------------
def _details_step(user):
    courses = catalog.course_names()
    guessed = catalog.guess_course(user["course"])
    with st.form("setup_details"):
        name = st.text_input("Full name", user["full_name"])
        c1, c2 = st.columns(2)
        course = c1.selectbox("Course", courses, index=courses.index(guessed),
                              help="Used to suggest the right subjects in the next step.")
        semester = c2.number_input("Current semester", 1, 12, int(user["semester"] or 1))
        specialisation = st.text_input("Specialisation / branch (optional)",
                                       placeholder="e.g. Finance, Marketing, CSE, Corporate Law")
        submitted = st.form_submit_button("Save and continue →", type="primary")
    if submitted:
        label = course if course != catalog.OTHER_COURSE else (user["course"] or "Other")
        if specialisation.strip():
            label = f"{label} ({specialisation.strip()})"
        try:
            authentication.update_profile(user["id"], name, label, semester)
            st.session_state["setup_picker_course"] = course
            _go(1)
            st.rerun()
        except authentication.AuthError as e:
            st.error(str(e))


# ---------------------------------------------------------------------------
# Step 2 - subjects
# ---------------------------------------------------------------------------
def _subjects_step(user):
    subjects = ss.get_subjects(user["id"])
    demo_ids = set(ss.demo_subject_ids(user["id"]))
    if subjects:
        st.markdown(f"**Your subjects ({len(subjects)})**")
        for s in subjects:
            c1, c2 = st.columns([5, 1])
            tag = badge("demo", "amber") if s["id"] in demo_ids else ""
            c1.markdown(f"**{escape(s['name'])}** {tag}<span class='pp-muted'> · exam "
                        f"{date.fromisoformat(s['exam_date']).strftime('%d %b %Y')} ({s['days_left']} days) · "
                        f"{s['chapter_count']} chapters · {s['total_hours']:g} h · priority {s['priority']}</span>",
                        unsafe_allow_html=True)
            if c2.button("Remove", key=f"setup_rm_{s['id']}"):
                ss.delete_subject(user["id"], s["id"])
                st.rerun()
        if demo_ids:
            if st.button("Remove the demo subjects"):
                ss.remove_demo_data(user["id"], include_sample_questions=False)
                st.rerun()
        st.caption("You can edit any subject, exam date or chapter later on the Subjects & Syllabus page "
                   "or from the Dashboard.")
        st.divider()

    st.markdown("#### Add subjects from your course")
    if catalog_subject_picker(user, "setup_picker"):
        st.rerun()

    with st.expander("My subject is not in the list - add it manually"):
        if subject_with_chapters_form(user, "setup_manual"):
            st.rerun()
    if not subjects:
        st.info("Choose at least one subject to continue.")
    return bool(subjects)


# ---------------------------------------------------------------------------
# Step 5 - build the plan
# ---------------------------------------------------------------------------
def _build_step(user):
    settings = ss.get_settings(user["id"])
    subjects = ss.get_subjects(user["id"])
    if settings["weekday_hours_map"]:
        hours = ", ".join(f"{ss.WEEKDAYS[d][:3]} {h:g}h" for d, h in sorted(settings["weekday_hours_map"].items()))
    else:
        hours = f"{settings['daily_hours']:g} hours a day"
    rest = ", ".join(ss.WEEKDAYS[d] for d in settings["rest_days_list"]) or "none"
    st.markdown(f"""
**Study routine:** {hours}, starting at **{settings['start_time']}**, {settings['session_minutes']}-minute sessions
with {settings['break_minutes']}-minute breaks. Rest days: {rest}.

**Study timer:** {settings['pomodoro_study_min']} min focus / {settings['pomodoro_break_min']} min break ·
**Mock tests:** {settings['default_num_questions']} questions, {settings['minutes_per_question']:g} min each,
negative marking {fraction_label(settings['negative_fraction'])} of a question's marks (when switched on) ·
**Flashcards:** {settings['fc_difficult_days']} / {settings['fc_medium_days']} / {settings['fc_easy_days']} days.
""")
    if subjects:
        st.markdown("**How your preparation will run**")
        rows = []
        for s in subjects:
            exam = date.fromisoformat(s["exam_date"])
            revision_from = max(date.today(), exam - timedelta(days=scheduler.REVISION_WINDOW_DAYS))
            rows.append({"Subject": s["name"], "Exam": exam.strftime("%d %b %Y"), "Days left": s["days_left"],
                         "Study phase": f"now → {(revision_from - timedelta(days=1)).strftime('%d %b')}"
                         if revision_from > date.today() else "—",
                         "Revision phase": f"{revision_from.strftime('%d %b')} → "
                                           f"{(exam - timedelta(days=1)).strftime('%d %b')}",
                         "Chapters": s["chapter_count"], "Hours": s["total_hours"]})
        st.dataframe(rows, hide_index=True, width="stretch")
        st.caption("New chapters are studied first, ordered by priority. In the last week before each exam the plan "
                   "switches to revision, and the final two days are for quick final revision of every chapter. "
                   "After each mock test the plan adapts to your weak chapters.")

    sample_count = len([q for q in qs.get_questions(user["id"]) if q["is_sample"]])
    keep_samples = True
    if sample_count:
        keep_samples = st.checkbox(f"Keep the {sample_count} sample practice questions (Financial Management, "
                                   "Business Law, Cost Accounting) for mock tests", value=True)
    st.caption("Add questions for your own subjects any time in the Question Bank (one by one or from a CSV file) "
               "so you can take mock tests on them.")

    if st.button("Build my prep plan", type="primary", disabled=not subjects):
        if sample_count and not keep_samples:
            qs.delete_sample_questions(user["id"])
        plan = scheduler.regenerate_schedule(user["id"])
        ss.set_setup_done(user["id"])
        st.session_state.pop("setup_step", None)
        if plan:
            revision = sum(1 for p in plan if p["session_type"] == "revision")
            flash("success", f"Your prep plan is ready: {len(plan)} sessions ({len(plan) - revision} study, "
                             f"{revision} revision). Today's sessions are below.")
        else:
            flash("warning", "Setup finished, but no sessions could be planned. Check your study hours and exam dates "
                             "in Settings.")
        navigate_to("Dashboard")
    if not subjects:
        st.warning("Go back and choose at least one subject.")


def render(user):
    st.title("Set up your preparation")
    st.write("Tell PrepPilot about yourself, your subjects and your routine. Your study plan and revision "
             "schedule are built from exactly what you enter here, and everything can be changed later.")
    step = st.session_state.get("setup_step", 0)
    _progress(step)
    settings = ss.get_settings(user["id"])

    if step == 0:
        st.subheader("1. Your details")
        _details_step(user)
        _nav(step, next_label="Skip this step →", primary=False)
    elif step == 1:
        st.subheader("2. Choose your subjects")
        has_subjects = _subjects_step(user)
        _nav(step, can_continue=has_subjects)
    elif step == 2:
        st.subheader("3. Your study routine")
        st.write("How much time can you study, and when do you start?")
        if routine_form(user, settings, "setup", submit_label="Save and continue →", regenerate_option=False):
            _go(3)
            st.rerun()
        _nav(step, next_label="Skip this step →", primary=False)
    elif step == 3:
        st.subheader("4. Timers & tests")
        st.write("Choose your Pomodoro timer, mock test defaults and flashcard repeat days.")
        if timers_and_tests_form(user, settings, "setup", submit_label="Save and continue →"):
            _go(4)
            st.rerun()
        _nav(step, next_label="Skip this step →", primary=False)
    else:
        st.subheader("5. Build your prep plan")
        _build_step(user)
        _nav(step)

    st.divider()
    if st.button("Skip setup for now", key="setup_skip"):
        ss.set_setup_done(user["id"])
        st.session_state.pop("setup_step", None)
        flash("info", "Setup skipped. You can run it again from Settings → Data.")
        navigate_to("Dashboard")
