"""Question Bank page: browse/filter, add, edit, delete, bookmark, import CSV, download template."""

import pandas as pd
import streamlit as st

from services import question_service as qs
from services import revision_service as rs
from services import subject_service as ss
from views.components import badge, empty_state, flash


def _question_form(user, key, question=None):
    """Add/edit form. Subjects/chapters are suggested from the syllabus but any name can be typed."""
    syllabus = {s["name"]: [c["name"] for c in ss.get_chapters(user["id"], s["id"])]
                for s in ss.get_subjects(user["id"])}
    for name in qs.get_question_subjects(user["id"]):
        syllabus.setdefault(name, [])
        for ch in qs.get_question_chapters(user["id"], name):
            if ch not in syllabus[name]:
                syllabus[name].append(ch)

    c1, c2 = st.columns(2)
    subject_options = sorted(syllabus) + ["Other (type below)"]
    default_subject = question["subject"] if question else (subject_options[0] if syllabus else "Other (type below)")
    subject_choice = c1.selectbox("Subject", subject_options,
                                  index=subject_options.index(default_subject) if default_subject in subject_options
                                  else len(subject_options) - 1, key=f"{key}_subj")
    chapter_options = (syllabus.get(subject_choice, []) or []) + ["Other (type below)"]
    default_chapter = question["chapter"] if question else chapter_options[0]
    chapter_choice = c2.selectbox("Chapter", chapter_options,
                                  index=chapter_options.index(default_chapter) if default_chapter in chapter_options
                                  else len(chapter_options) - 1, key=f"{key}_chap")

    with st.form(key, clear_on_submit=question is None):
        c1, c2 = st.columns(2)
        new_subject = c1.text_input("New subject name", disabled=subject_choice != "Other (type below)",
                                    value=question["subject"] if question and subject_choice.startswith("Other") else "")
        new_chapter = c2.text_input("New chapter name", disabled=chapter_choice != "Other (type below)",
                                    value=question["chapter"] if question and chapter_choice.startswith("Other") else "")
        text = st.text_area("Question text", value=question["question_text"] if question else "")
        o1, o2 = st.columns(2)
        option_a = o1.text_input("Option A", value=question["option_a"] if question else "")
        option_b = o2.text_input("Option B", value=question["option_b"] if question else "")
        option_c = o1.text_input("Option C", value=question["option_c"] if question else "")
        option_d = o2.text_input("Option D", value=question["option_d"] if question else "")
        d1, d2, d3 = st.columns(3)
        correct = d1.selectbox("Correct answer", qs.OPTION_LETTERS,
                               index=qs.OPTION_LETTERS.index(question["correct_option"]) if question else 0)
        difficulty = d2.selectbox("Difficulty", qs.DIFFICULTIES,
                                  index=qs.DIFFICULTIES.index(question["difficulty"]) if question else 1)
        marks = d3.number_input("Marks", 0.5, 20.0, float(question["marks"]) if question else 1.0, 0.5)
        explanation = st.text_area("Answer explanation", value=question["explanation"] if question else "")
        submitted = st.form_submit_button("Save changes" if question else "Add question", type="primary")
    if submitted:
        return {
            "subject": new_subject if subject_choice.startswith("Other") else subject_choice,
            "chapter": new_chapter if chapter_choice.startswith("Other") else chapter_choice,
            "question_text": text, "option_a": option_a, "option_b": option_b, "option_c": option_c,
            "option_d": option_d, "correct_option": correct, "difficulty": difficulty, "marks": marks,
            "explanation": explanation,
        }
    return None


def _browse_tab(user):
    subjects = qs.get_question_subjects(user["id"])
    c1, c2, c3, c4 = st.columns([1.2, 1.5, 0.8, 1.2])
    subject = c1.selectbox("Subject", ["All"] + subjects, key="qb_subject")
    chapters = qs.get_question_chapters(user["id"], subject) if subject != "All" else []
    chosen_chapters = c2.multiselect("Chapters", chapters, key="qb_chapters", disabled=subject == "All")
    difficulty = c3.selectbox("Difficulty", ["Mixed"] + qs.DIFFICULTIES, key="qb_diff")
    search = c4.text_input("Search text", key="qb_search")

    questions = qs.get_questions(user["id"], None if subject == "All" else subject, chosen_chapters or None,
                                 difficulty, search.strip() or None)
    st.caption(f"{len(questions)} question(s) match. Sample questions are marked as practice material.")
    if not questions:
        empty_state("No questions match these filters.")
        return

    bookmarks = rs.bookmarked_ids(user["id"])
    df = pd.DataFrame([{
        "ID": q["id"], "Subject": q["subject"], "Chapter": q["chapter"], "Question": q["question_text"],
        "Difficulty": q["difficulty"], "Marks": q["marks"], "Sample": "Yes" if q["is_sample"] else "",
        "Bookmarked": "★" if q["id"] in bookmarks else "",
    } for q in questions])
    event = st.dataframe(df, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key="qb_table", height=360)
    selected_rows = event.selection.rows if event and event.selection else []
    if not selected_rows:
        st.caption("Select a row to view, edit, bookmark or delete that question.")
        return

    question = questions[selected_rows[0]]
    with st.container(border=True):
        st.markdown(f"**Q{question['id']}.** {question['question_text']}")
        for letter in qs.OPTION_LETTERS:
            text = question["option_" + letter.lower()]
            mark = " ✅" if letter == question["correct_option"] else ""
            st.markdown(f"{letter}. {text}{mark}")
        st.markdown(f"<span class='pp-muted'>{question['explanation']}</span>", unsafe_allow_html=True)
        st.markdown(badge(question["difficulty"], "indigo") + badge(f"{question['marks']:g} marks", "grey")
                    + (badge("Sample practice material", "amber") if question["is_sample"] else ""),
                    unsafe_allow_html=True)
        b1, b2, b3 = st.columns(3)
        if question["id"] in bookmarks:
            if b1.button("Remove bookmark", key=f"unbm_{question['id']}"):
                rs.remove_bookmark(user["id"], question["id"])
                st.rerun()
        elif b1.button("Bookmark as important", key=f"bm_{question['id']}"):
            rs.add_bookmark(user["id"], question["id"])
            flash("success", "Bookmarked. You will find it in the Revision Centre.")
            st.rerun()
        if b2.button("Make flashcard", key=f"fc_{question['id']}"):
            try:
                rs.flashcard_from_question(user["id"], question["id"])
                flash("success", "Flashcard created.")
                st.rerun()
            except rs.RevisionError as e:
                st.warning(str(e))
        with b3.popover("Delete question"):
            st.write("Past test results keep their own copy of this question.")
            if st.button("Yes, delete it", key=f"del_q_{question['id']}"):
                qs.delete_question(user["id"], question["id"])
                flash("success", "Question deleted.")
                st.rerun()

        with st.expander("Edit this question"):
            data = _question_form(user, f"edit_q_{question['id']}", question)
            if data:
                try:
                    qs.update_question(user["id"], question["id"], data)
                    flash("success", "Question updated.")
                    st.rerun()
                except qs.QuestionError as e:
                    st.error(str(e))


def _import_tab(user):
    st.markdown("Upload a CSV with these columns: `" + "`, `".join(qs.REQUIRED_COLUMNS) +
                "` and optionally `" + "`, `".join(qs.OPTIONAL_COLUMNS) + "`. "
                "`correct_answer` must be A, B, C or D; `difficulty` must be Easy, Medium or Hard.")
    c1, c2, _ = st.columns([1, 1, 2])
    c1.download_button("Download CSV template", qs.csv_template_bytes(), "preppilot_question_template.csv",
                       "text/csv")
    c2.download_button("Export my question bank", qs.export_questions_csv(user["id"]), "my_question_bank.csv",
                       "text/csv")

    uploaded = st.file_uploader("CSV file", type=["csv"], key="qb_csv")
    if not uploaded:
        return
    try:
        rows, errors = qs.parse_csv(uploaded.getvalue())
    except qs.QuestionError as e:
        st.error(f"This file cannot be imported: {e}")
        return
    st.write(f"**{len(rows)}** valid row(s), **{len(errors)}** row(s) with problems.")
    if errors:
        with st.expander("Rows that will be skipped", expanded=True):
            for err in errors[:50]:
                st.markdown(f"- {err}")
            if len(errors) > 50:
                st.markdown(f"...and {len(errors) - 50} more")
    if rows:
        st.dataframe(pd.DataFrame(rows)[["subject", "chapter", "question_text", "correct_option", "difficulty",
                                         "marks"]].head(20), hide_index=True, width="stretch")
        if st.button(f"Import {len(rows)} valid question(s)", type="primary"):
            count = qs.import_questions(user["id"], rows)
            flash("success", f"Imported {count} question(s).")
            st.rerun()


def render(user):
    st.title("Question Bank")
    st.caption(f"{qs.count_questions(user['id'])} questions in your bank")
    tab_browse, tab_add, tab_import = st.tabs(["Browse & edit", "Add question", "Import / export CSV"])
    with tab_browse:
        _browse_tab(user)
    with tab_add:
        data = _question_form(user, "add_question_form")
        if data:
            try:
                qs.add_question(user["id"], data)
                flash("success", "Question added.")
                st.rerun()
            except qs.QuestionError as e:
                st.error(str(e))
        if qs.count_questions(user["id"]) == 0 or not any(q["is_sample"] for q in qs.get_questions(user["id"])):
            st.markdown("---")
            if st.button("Load the sample question bank (Financial Management, Business Law, Cost Accounting)"):
                n = qs.load_sample_question_bank(user["id"])
                flash("success", f"Loaded {n} sample practice questions.")
                st.rerun()
    with tab_import:
        _import_tab(user)
