"""Subjects & Syllabus page: add/edit/delete subjects and chapters, update progress."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from services import subject_service as ss
from views.components import badge, days_badge, empty_state, flash
from views.forms import catalog_subject_picker, subject_with_chapters_form


def _subject_form(key, subject=None):
    """Shared add/edit form. Returns dict of values when submitted, else None."""
    with st.form(key, clear_on_submit=subject is None):
        name = st.text_input("Subject name", value=subject["name"] if subject else "")
        c1, c2, c3 = st.columns(3)
        exam_default = date.fromisoformat(subject["exam_date"]) if subject else date.today() + timedelta(days=30)
        exam_date = c1.date_input("Examination date", value=exam_default)
        total = c2.number_input("Total marks", 1, 1000, value=subject["total_marks"] if subject else 100)
        duration = c3.number_input("Exam duration (minutes)", 10, 600,
                                   value=subject["exam_duration_min"] if subject else 180)
        c4, c5, c6 = st.columns(3)
        priority = c4.selectbox("Priority", ss.PRIORITIES,
                                index=ss.PRIORITIES.index(subject["priority"]) if subject else 1)
        difficulty = c5.selectbox("Difficulty", ss.SUBJECT_DIFFICULTIES,
                                  index=ss.SUBJECT_DIFFICULTIES.index(subject["difficulty"]) if subject else 1)
        target = c6.number_input("Target marks", 0, 1000, value=subject["target_marks"] if subject else 60)
        submitted = st.form_submit_button("Save subject" if subject else "Add subject", type="primary")
    if submitted:
        return dict(name=name, exam_date=exam_date, total_marks=total, duration=duration,
                    priority=priority, difficulty=difficulty, target_marks=target)
    return None


def _chapter_section(user, subject):
    chapters = ss.get_chapters(user["id"], subject["id"])
    if chapters:
        st.markdown("**Chapters** - edit completion and revision status directly in the table, then save.")
        df = pd.DataFrame([{
            "id": c["id"], "Chapter": c["name"], "Est. hours": c["est_hours"], "Difficulty (1-5)": c["difficulty"],
            "Completion %": c["completion_pct"], "Revision status": c["revision_status"],
            "Mock accuracy %": c["mock_accuracy"],
        } for c in chapters])
        edited = st.data_editor(
            df, key=f"chap_editor_{subject['id']}", hide_index=True, width="stretch",
            disabled=["id", "Mock accuracy %"],
            column_config={
                "id": None,
                "Est. hours": st.column_config.NumberColumn(min_value=0.5, max_value=200, step=0.5),
                "Difficulty (1-5)": st.column_config.NumberColumn(min_value=1, max_value=5, step=1),
                "Completion %": st.column_config.NumberColumn(min_value=0, max_value=100, step=5),
                "Revision status": st.column_config.SelectboxColumn(options=ss.REVISION_STATUSES, required=True),
                "Mock accuracy %": st.column_config.NumberColumn(format="%.0f"),
            })
        col_a, col_b = st.columns([1, 3])
        if col_a.button("Save chapter changes", key=f"save_ch_{subject['id']}", type="primary"):
            errors = 0
            for _, row in edited.iterrows():
                try:
                    ss.update_chapter(user["id"], int(row["id"]), str(row["Chapter"]), float(row["Est. hours"]),
                                      int(row["Difficulty (1-5)"]), float(row["Completion %"]),
                                      row["Revision status"])
                except ss.SubjectError as e:
                    errors += 1
                    st.error(f"{row['Chapter']}: {e}")
            if not errors:
                flash("success", "Chapter progress saved.")
                st.rerun()

        with st.expander("Delete a chapter"):
            options = {c["name"]: c["id"] for c in chapters}
            to_delete = st.selectbox("Chapter", list(options), key=f"del_ch_sel_{subject['id']}")
            confirm = st.checkbox("I understand this also removes its planned sessions",
                                  key=f"del_ch_ok_{subject['id']}")
            if st.button("Delete chapter", key=f"del_ch_{subject['id']}", disabled=not confirm):
                ss.delete_chapter(user["id"], options[to_delete])
                flash("success", f"Deleted chapter '{to_delete}'.")
                st.rerun()
    else:
        empty_state("No chapters yet. Add the chapters of this subject below.")

    with st.form(f"add_chapter_{subject['id']}", clear_on_submit=True):
        st.markdown("**Add chapter**")
        c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
        name = c1.text_input("Chapter name")
        hours = c2.number_input("Est. hours", 0.5, 200.0, 5.0, 0.5)
        difficulty = c3.number_input("Difficulty 1-5", 1, 5, 3)
        completion = c4.number_input("Completion %", 0, 100, 0, 5)
        if st.form_submit_button("Add chapter"):
            try:
                ss.add_chapter(user["id"], subject["id"], name, hours, difficulty, completion)
                flash("success", f"Added chapter '{name.strip()}'.")
                st.rerun()
            except ss.SubjectError as e:
                st.error(str(e))


def render(user):
    st.title("Subjects & Syllabus")
    subjects = ss.get_subjects(user["id"])

    with st.expander("Add subjects from your course (B.Tech, BBA, B.Com, MBA, Law, BCA, B.Sc, BA…)",
                     expanded=not subjects):
        if catalog_subject_picker(user, "subjects_picker"):
            st.rerun()
    with st.expander("Add a subject manually"):
        if subject_with_chapters_form(user, "subjects_add"):
            st.rerun()

    if not subjects:
        empty_state("You have not added any subjects yet. Add one above with all its chapters.")
        return

    st.caption(f"Overall syllabus completion: {ss.overall_completion(user['id']):.0f}% "
               "(weighted by estimated chapter hours)")

    for subject in subjects:
        header = (f"{subject['name']}  ·  exam {date.fromisoformat(subject['exam_date']).strftime('%d %b %Y')}"
                  f"  ·  {subject['completion_pct']:.0f}% complete")
        with st.expander(header):
            st.markdown(
                days_badge(subject["days_left"]) + badge(f"Priority: {subject['priority']}", "indigo")
                + badge(f"Difficulty: {subject['difficulty']}", "grey")
                + badge(f"Target {subject['target_marks']}/{subject['total_marks']}", "grey")
                + badge(f"{subject['chapter_count']} chapters · {subject['total_hours']:g} h", "grey"),
                unsafe_allow_html=True)
            st.progress(min(1.0, subject["completion_pct"] / 100))

            tab_ch, tab_edit = st.tabs(["Chapters & progress", "Edit / delete subject"])
            with tab_ch:
                _chapter_section(user, subject)
            with tab_edit:
                values = _subject_form(f"edit_subject_{subject['id']}", subject)
                if values:
                    try:
                        ss.update_subject(user["id"], subject["id"], **values)
                        flash("success", "Subject updated. Regenerate your timetable if you changed the exam date.")
                        st.rerun()
                    except ss.SubjectError as e:
                        st.error(str(e))
                st.markdown("---")
                confirm = st.checkbox("Delete this subject, its chapters and its planned sessions "
                                      "(logged study time and test history are kept)",
                                      key=f"del_sub_ok_{subject['id']}")
                if st.button("Delete subject", key=f"del_sub_{subject['id']}", disabled=not confirm):
                    ss.delete_subject(user["id"], subject["id"])
                    flash("success", f"Deleted subject '{subject['name']}'.")
                    st.rerun()
