"""
Forms where the student enters their own values. They are shared by the setup wizard,
the Settings page, the Study Planner and the Subjects page, so each value is edited in one consistent way.
"""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from services import scheduler
from services import subject_service as ss
from views.components import flash

NEGATIVE_CHOICES = {"¼ of the question's marks": 0.25, "⅓ of the question's marks": 1 / 3,
                    "½ of the question's marks": 0.5, "Full marks": 1.0}


def fraction_label(fraction):
    for label, value in NEGATIVE_CHOICES.items():
        if abs(value - fraction) < 1e-6:
            return label.replace(" of the question's marks", "")
    return f"{fraction:g} ×"


# ---------------------------------------------------------------------------
# Study routine
# ---------------------------------------------------------------------------
def routine_form(user, settings, key, submit_label="Save study routine", regenerate_option=True):
    """Daily hours, exact start time, session/break length, rest days and optional per-weekday hours.
    Returns True when saved."""
    per_day = st.toggle("Different study hours on different days (e.g. more on weekends)",
                        value=bool(settings["weekday_hours_map"]), key=f"{key}_perday")
    with st.form(f"{key}_routine_form"):
        c1, c2 = st.columns(2)
        daily_hours = c1.number_input("Study hours per day", 0.0, 16.0, float(settings["daily_hours"]), 0.5,
                                      disabled=per_day, help="Total study time you can give on a normal day.")
        start = c2.time_input("First session starts at", ss.parse_time(settings["start_time"] or "09:00"),
                              step=900, help="Sessions are placed one after another from this time.")
        c3, c4 = st.columns(2)
        session_len = c3.number_input("Length of one study session (minutes)", 15, 180,
                                      int(settings["session_minutes"]), 5)
        break_len = c4.number_input("Break between sessions (minutes)", 0, 60, int(settings["break_minutes"]), 5)

        weekday_hours = {}
        if per_day:
            st.markdown("**Hours for each day of the week**")
            cols = st.columns(7)
            for i, name in enumerate(ss.WEEKDAYS):
                weekday_hours[i] = cols[i].number_input(name[:3], 0.0, 16.0, float(ss.hours_for_weekday(settings, i)),
                                                        0.5, key=f"{key}_wd_{i}")
        rest = st.multiselect("Rest days (no study planned)", ss.WEEKDAYS,
                              default=[ss.WEEKDAYS[d] for d in settings["rest_days_list"]])
        regenerate = st.checkbox("Rebuild my timetable with these settings", value=True) if regenerate_option else False
        submitted = st.form_submit_button(submit_label, type="primary")
    if submitted:
        try:
            if per_day:
                daily_hours = max(weekday_hours.values()) if weekday_hours else daily_hours
            ss.update_study_preferences(user["id"], daily_hours, start, session_len, break_len,
                                        [ss.WEEKDAYS.index(d) for d in rest], weekday_hours if per_day else {})
            if regenerate:
                plan = scheduler.regenerate_schedule(user["id"])
                flash("success", f"Study routine saved and timetable rebuilt ({len(plan)} sessions).")
            else:
                flash("success", "Study routine saved.")
            return True
        except ss.SubjectError as e:
            st.error(str(e))
    return False


def day_override_section(user, settings, key):
    st.markdown("**Change your hours for one specific date** (exam of another course, a trip, a festival…)")
    with st.form(f"{key}_override_form"):
        c1, c2 = st.columns(2)
        day = c1.date_input("Date", value=date.today(), min_value=date.today())
        hours = c2.number_input("Hours available on that date", 0.0, 16.0, 0.0, 0.5)
        regen = st.checkbox("Rebuild timetable afterwards", value=True)
        if st.form_submit_button("Save for this date"):
            ss.set_day_override(user["id"], day, hours)
            if regen:
                scheduler.regenerate_schedule(user["id"])
            flash("success", f"Hours for {day.strftime('%d %b')} set to {hours:g}.")
            st.rerun()
    overrides = {k: v for k, v in settings["overrides"].items() if k >= date.today().isoformat()}
    for day_iso, hours in sorted(overrides.items()):
        c1, c2 = st.columns([4, 1])
        c1.write(f"{date.fromisoformat(day_iso).strftime('%a %d %b %Y')}: {hours:g} hours")
        if c2.button("Remove", key=f"{key}_rm_ov_{day_iso}"):
            ss.remove_day_override(user["id"], day_iso)
            st.rerun()


# ---------------------------------------------------------------------------
# Timers, tests and flashcards
# ---------------------------------------------------------------------------
def timers_and_tests_form(user, settings, key, submit_label="Save timer & test settings"):
    """Returns True when saved."""
    with st.form(f"{key}_timers_form"):
        st.markdown("**Study timer (Pomodoro)**")
        c1, c2 = st.columns(2)
        pomo_study = c1.number_input("Focus time (minutes)", 1, 180, int(settings["pomodoro_study_min"]))
        pomo_break = c2.number_input("Break time (minutes)", 1, 60, int(settings["pomodoro_break_min"]))

        st.markdown("**Mock tests** (defaults; you can still change them for each test)")
        c3, c4, c5 = st.columns(3)
        num_q = c3.number_input("Number of questions", 1, 200, int(settings["default_num_questions"]))
        per_q = c4.number_input("Minutes per question", 0.25, 30.0, float(settings["minutes_per_question"]), 0.25)
        labels = list(NEGATIVE_CHOICES)
        current = next((i for i, v in enumerate(NEGATIVE_CHOICES.values())
                        if abs(v - settings["negative_fraction"]) < 1e-6), 0)
        neg_label = c5.selectbox("Negative marking deducts", labels, index=current,
                                 help="Used only when you switch negative marking on for a test.")

        st.markdown("**Flashcards** - after rating a card, show it again in…")
        d1, d2, d3 = st.columns(3)
        fc_diff = d1.number_input("Difficult (days)", 1, 365, int(settings["fc_difficult_days"]))
        fc_med = d2.number_input("Medium (days)", 1, 365, int(settings["fc_medium_days"]))
        fc_easy = d3.number_input("Easy (days)", 1, 365, int(settings["fc_easy_days"]))
        submitted = st.form_submit_button(submit_label, type="primary")
    if submitted:
        try:
            ss.update_pomodoro_settings(user["id"], pomo_study, pomo_break)
            ss.update_exam_settings(user["id"], per_q, num_q, NEGATIVE_CHOICES[neg_label])
            ss.update_flashcard_settings(user["id"], fc_diff, fc_med, fc_easy)
            st.session_state.pop("pomo", None)          # restart the timer with the new lengths
            flash("success", "Timer, test and flashcard settings saved.")
            return True
        except ss.SubjectError as e:
            st.error(str(e))
    return False


# ---------------------------------------------------------------------------
# A subject together with all its chapters
# ---------------------------------------------------------------------------
def _empty_chapter_table(rows=5):
    # Float NaN (not None) so empty number cells show as blank instead of "None"
    # Difficulty and completion start at sensible values; hours must be typed by the student
    return pd.DataFrame({"Chapter": pd.Series([""] * rows, dtype="object"),
                         "Est. hours": pd.Series([float("nan")] * rows, dtype="float64"),
                         "Difficulty (1-5)": pd.Series([3] * rows, dtype="int64"),
                         "Completed %": pd.Series([0.0] * rows, dtype="float64")})


def subject_with_chapters_form(user, key):
    """Enter a subject and type all its chapters in one table. Returns the new subject id or None."""
    version = st.session_state.get(f"{key}_version", 0)      # bump to clear the form after saving
    with st.form(f"{key}_form_{version}"):
        name = st.text_input("Subject name", placeholder="e.g. Marketing Management")
        c1, c2, c3 = st.columns(3)
        exam_date = c1.date_input("Exam date", value=date.today() + timedelta(days=30), min_value=date.today())
        total = c2.number_input("Total marks", 1, 1000, 100)
        duration = c3.number_input("Exam duration (minutes)", 10, 600, 180, 10)
        c4, c5, c6 = st.columns(3)
        priority = c4.selectbox("Priority", ss.PRIORITIES, index=1)
        difficulty = c5.selectbox("How difficult is it for you?", ss.SUBJECT_DIFFICULTIES, index=1)
        target = c6.number_input("Your target marks", 0, 1000, 60)

        st.markdown("**Chapters** - type one chapter per row with its estimated hours (empty rows are ignored). "
                    "Need more rows? Use the + at the bottom of the table.")
        chapters = st.data_editor(
            _empty_chapter_table(), num_rows="dynamic", hide_index=True, width="stretch",
            key=f"{key}_chapters_{version}",
            column_config={
                "Chapter": st.column_config.TextColumn(help="Chapter or unit name"),
                "Est. hours": st.column_config.NumberColumn(min_value=0.5, max_value=200, step=0.5,
                                                            help="How many hours you think it needs in total"),
                "Difficulty (1-5)": st.column_config.NumberColumn(min_value=1, max_value=5, step=1,
                                                                  help="1 = very easy, 5 = very hard"),
                "Completed %": st.column_config.NumberColumn(min_value=0, max_value=100, step=5,
                                                             help="How much you have already studied"),
            })
        submitted = st.form_submit_button("Save subject and chapters", type="primary")
    if not submitted:
        return None

    rows = []
    for _, row in chapters.iterrows():
        chapter_name = str(row["Chapter"] or "").strip()
        if not chapter_name or chapter_name.lower() == "nan":
            continue
        rows.append((chapter_name,
                     float(row["Est. hours"]) if pd.notna(row["Est. hours"]) else None,
                     int(row["Difficulty (1-5)"]) if pd.notna(row["Difficulty (1-5)"]) else 3,
                     float(row["Completed %"]) if pd.notna(row["Completed %"]) else 0.0))
    missing_hours = [r[0] for r in rows if r[1] is None]
    if not rows:
        st.error("Add at least one chapter with its estimated hours.")
        return None
    if missing_hours:
        st.error("Enter estimated hours for: " + ", ".join(missing_hours))
        return None
    if len({r[0].lower() for r in rows}) != len(rows):
        st.error("Two chapters have the same name.")
        return None
    try:
        subject_id = ss.add_subject(user["id"], name, exam_date, total, duration, priority, difficulty, target)
    except ss.SubjectError as e:
        st.error(str(e))
        return None
    for chapter_name, hours, chapter_difficulty, completion in rows:
        ss.add_chapter(user["id"], subject_id, chapter_name, hours, chapter_difficulty, completion)
    st.session_state[f"{key}_version"] = version + 1
    flash("success", f"Saved '{name.strip()}' with {len(rows)} chapter(s).")
    return subject_id


# ---------------------------------------------------------------------------
# Choose subjects from the course library
# ---------------------------------------------------------------------------
def _chapters_from_table(table):
    rows = []
    for _, row in table.iterrows():
        chapter_name = str(row["Chapter"] or "").strip()
        if not chapter_name or chapter_name.lower() == "nan":
            continue
        hours = float(row["Est. hours"]) if pd.notna(row["Est. hours"]) else None
        if hours is None:
            raise ss.SubjectError(f"Enter estimated hours for '{chapter_name}'.")
        rows.append((chapter_name, hours,
                     int(row["Difficulty (1-5)"]) if pd.notna(row["Difficulty (1-5)"]) else 3,
                     float(row["Completed %"]) if pd.notna(row["Completed %"]) else 0.0))
    return rows


def catalog_subject_picker(user, key):
    """Pick a course, tick its subjects, adjust exam dates and chapters, save them all.
    Returns the number of subjects saved (0 if nothing was saved this run)."""
    from services import catalog

    existing = {s["name"].lower() for s in ss.get_subjects(user["id"])}
    courses = catalog.course_names()
    default_course = st.session_state.get(f"{key}_course") or catalog.guess_course(user.get("course"))
    c1, c2 = st.columns([1.2, 1])
    course = c1.selectbox("Your course", courses, index=courses.index(default_course), key=f"{key}_course_box")
    st.session_state[f"{key}_course"] = course
    show_all = c2.checkbox("Show subjects from all courses", key=f"{key}_all",
                           help="Useful for electives or a course that is not listed.")
    options = sorted(catalog.SUBJECT_LIBRARY) if show_all else catalog.subjects_for_course(course)
    options = [o for o in options if o.lower() not in existing]
    if f"{key}_retry" in st.session_state:          # subjects that failed to save stay selected
        st.session_state[f"{key}_chosen"] = [o for o in st.session_state.pop(f"{key}_retry") if o in options]
    chosen = st.multiselect("Choose your subjects for this exam season", options, key=f"{key}_chosen",
                            placeholder="Click to pick one or more subjects")
    if not chosen:
        st.caption("Each subject comes with its usual chapters and estimated hours. You can change everything "
                   "before saving. A subject that is not in the list can be added manually below.")
        return 0

    version = st.session_state.get(f"{key}_version", 0)
    with st.form(f"{key}_catalog_form_{version}"):
        st.markdown(f"**Set the details for {len(chosen)} subject(s)** - especially the exam dates.")
        entries = []
        for i, subject in enumerate(chosen):
            with st.expander(subject, expanded=i == 0):
                c1, c2, c3 = st.columns(3)
                exam_date = c1.date_input("Exam date", value=date.today() + timedelta(days=21 + 3 * i),
                                          min_value=date.today(), key=f"{key}_{version}_date_{i}")
                total = c2.number_input("Total marks", 1, 1000, 100, key=f"{key}_{version}_marks_{i}")
                duration = c3.number_input("Exam duration (minutes)", 10, 600, 180, 10,
                                           key=f"{key}_{version}_dur_{i}")
                c4, c5, c6 = st.columns(3)
                priority = c4.selectbox("Priority", ss.PRIORITIES, index=1, key=f"{key}_{version}_pri_{i}")
                difficulty = c5.selectbox("How difficult is it for you?", ss.SUBJECT_DIFFICULTIES, index=1,
                                          key=f"{key}_{version}_diff_{i}")
                target = c6.number_input("Your target marks", 0, 1000, 60, key=f"{key}_{version}_target_{i}")
                table = pd.DataFrame(
                    [{"Chapter": n, "Est. hours": float(h), "Difficulty (1-5)": d, "Completed %": 0.0}
                     for n, h, d in catalog.chapters_for(subject)])
                st.caption("Edit hours, difficulty and how much you have already completed. Delete a row you "
                           "don't need (select it and press Delete), or add rows with +.")
                edited = st.data_editor(
                    table, num_rows="dynamic", hide_index=True, width="stretch", key=f"{key}_{version}_ch_{i}",
                    column_config={
                        "Est. hours": st.column_config.NumberColumn(min_value=0.5, max_value=200, step=0.5),
                        "Difficulty (1-5)": st.column_config.NumberColumn(min_value=1, max_value=5, step=1),
                        "Completed %": st.column_config.NumberColumn(min_value=0, max_value=100, step=5),
                    })
                entries.append((subject, exam_date, total, duration, priority, difficulty, target, edited))
        submitted = st.form_submit_button(f"Save {len(chosen)} subject(s)", type="primary")
    if not submitted:
        return 0

    saved, errors, failed = 0, [], []
    for subject, exam_date, total, duration, priority, difficulty, target, edited in entries:
        try:
            chapters = _chapters_from_table(edited)
            ss.add_subject_with_chapters(user["id"], subject, exam_date, total, duration, priority, difficulty,
                                         target, chapters)
            saved += 1
        except ss.SubjectError as e:
            errors.append(f"{subject}: {e}")
            failed.append(subject)
    for err in errors:
        # If some subjects were saved the page reloads, so keep the errors for after the reload
        flash("error", err) if saved else st.error(err)
    if saved:
        st.session_state[f"{key}_version"] = version + 1
        st.session_state.pop(f"{key}_chosen", None)
        st.session_state[f"{key}_retry"] = failed
        flash("success", f"Saved {saved} subject(s) with their chapters.")
    return saved
