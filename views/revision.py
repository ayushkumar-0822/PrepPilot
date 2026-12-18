"""Smart Revision Centre: mistakes, review flags, bookmarks, weak/due chapters, flashcards and retake tests."""

from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from services import adaptive_engine, exam_engine
from services import question_service as qs
from services import revision_service as rs
from services import subject_service as ss
from views.components import badge, empty_state, flash, navigate_to


def _start_practice(user, question_ids=None, subject=None, chapters=None, title="Practice", test_type="Custom practice",
                    limit=10):
    try:
        questions = exam_engine.select_questions(user["id"], limit, subject=subject, chapters=chapters,
                                                 question_ids=question_ids, allow_fewer=True)
        settings = ss.get_settings(user["id"])
        exam_engine.create_test(user["id"], questions, test_type, title,
                                max(1, int(round(len(questions) * settings["minutes_per_question"]))),
                                subject=subject, chapters=chapters, negative_fraction=settings["negative_fraction"])
        st.session_state.pop("result_test_id", None)
        navigate_to("Mock Exams")
    except exam_engine.ExamError as e:
        st.error(str(e) + " Add questions for this chapter in the Question Bank.")


def _question_list(user, items, kind):
    if not items:
        empty_state({"incorrect": "No unresolved incorrect answers.", "review": "No questions marked for review.",
                     "bookmark": "No bookmarked questions. Bookmark questions from test results or the "
                                 "question bank."}[kind])
        return
    for item in items:
        with st.expander(f"{item['subject']} · {item['chapter']} — {item['question_text'][:90]}"):
            st.markdown(f"**{item['question_text']}**")
            for letter in "ABCD":
                mark = "  ← correct answer" if letter == item["correct_option"] else ""
                st.markdown(f"{letter}. {item['option_' + letter.lower()]}{mark}")
            st.info(item["explanation"] or "No explanation provided.")
            c1, c2, _ = st.columns([1, 1, 2])
            if kind == "bookmark":
                if c1.button("Remove bookmark", key=f"rmb_{item['item_id']}"):
                    rs.remove_bookmark(user["id"], item["id"])
                    st.rerun()
            elif c1.button("Mark as understood", key=f"res_{item['item_id']}"):
                rs.resolve_item(user["id"], item["item_id"])
                st.rerun()
            if c2.button("Make flashcard", key=f"mkfc_{kind}_{item['item_id']}"):
                try:
                    rs.flashcard_from_question(user["id"], item["id"])
                    flash("success", "Flashcard created.")
                    st.rerun()
                except rs.RevisionError as e:
                    st.warning(str(e))


def _chapters_tab(user):
    st.markdown("#### Weak chapters (mock accuracy below 60%)")
    weak = adaptive_engine.weak_chapters(user["id"])
    if not weak:
        empty_state("No weak chapters yet. Chapters appear here after mock tests show accuracy below 60%.")
    for c in weak:
        col1, col2 = st.columns([4, 1])
        accuracy_badge = badge("accuracy %.0f%%" % c["mock_accuracy"], "red")
        studied_badge = badge("%.0f%% studied" % c["completion_pct"], "grey")
        col1.markdown(f"**{escape(c['name'])}** <span class='pp-muted'>· {escape(c['subject_name'])}</span> "
                      f"{accuracy_badge}{studied_badge}", unsafe_allow_html=True)
        if col2.button("Practise", key=f"weak_{c['id']}"):
            _start_practice(user, subject=c["subject_name"], chapters=[c["name"]],
                            title=f"Weak chapter practice - {c['name']}", test_type="Chapter-wise")

    st.markdown("#### Chapters due for revision")
    due = rs.chapters_due_for_revision(user["id"])
    if not due:
        empty_state("No chapters are due for revision right now.")
    for c in due:
        col1, col2 = st.columns([4, 1])
        col1.markdown(f"**{escape(c['name'])}** <span class='pp-muted'>· {escape(c['subject_name'])}</span> "
                      f"{badge(c['reason'], 'amber')}", unsafe_allow_html=True)
        if col2.button("Mark revised", key=f"rev_ch_{c['id']}"):
            ss.mark_chapter_revised(user["id"], c["id"])
            flash("success", f"{c['name']} marked as revised. It will be due again in a week.")
            st.rerun()


def _flashcards_tab(user):
    due = rs.get_due_flashcards(user["id"])
    all_cards = rs.get_all_flashcards(user["id"])
    days = rs.rating_intervals(user["id"])
    st.caption(f"{len(due)} card(s) due today · {len(all_cards)} card(s) in total. Rating schedules the next "
               f"review: Difficult → {days['Difficult']} day(s), Medium → {days['Medium']} days, "
               f"Easy → {days['Easy']} days (change these in Settings → Timers & tests).")

    if due:
        idx = st.session_state.get("fc_index", 0) % len(due)
        card = due[idx]
        flipped = st.session_state.get("fc_flipped") == card["id"]
        side = card["back"] if flipped else card["front"]
        label = "Answer" if flipped else "Question"
        st.markdown(f"<div class='pp-flashcard'><div class='pp-metric-label'>{label} · "
                    f"{escape(card['subject'] or '')} {('· ' + escape(card['chapter'])) if card['chapter'] else ''}"
                    f"</div><div style='margin-top:10px'>{escape(side).replace(chr(10), '<br>')}</div></div>",
                    unsafe_allow_html=True)
        st.write("")
        if not flipped:
            c1, c2, _ = st.columns([1, 1, 3])
            if c1.button("Show answer", type="primary"):
                st.session_state["fc_flipped"] = card["id"]
                st.rerun()
            if c2.button("Skip"):
                st.session_state["fc_index"] = idx + 1
                st.rerun()
        else:
            c1, c2, c3, _ = st.columns([1, 1, 1, 2])
            for col, rating in zip((c1, c2, c3), ("Easy", "Medium", "Difficult")):
                if col.button(rating, key=f"rate_{rating}", width="stretch"):
                    next_due = rs.rate_flashcard(user["id"], card["id"], rating)
                    st.session_state["fc_flipped"] = None
                    flash("info", f"Next review on {next_due.strftime('%d %b')}.")
                    st.rerun()
    else:
        empty_state("No flashcards due today. Incorrect answers from mock tests become flashcards automatically.")

    with st.expander("Create a flashcard"):
        with st.form("new_flashcard", clear_on_submit=True):
            subjects = [s["name"] for s in ss.get_subjects(user["id"])] or qs.get_question_subjects(user["id"])
            subject = st.selectbox("Subject", subjects) if subjects else None
            front = st.text_area("Front (question)")
            back = st.text_area("Back (answer)")
            if st.form_submit_button("Add flashcard"):
                try:
                    rs.create_flashcard(user["id"], front, back, subject)
                    flash("success", "Flashcard added and due today.")
                    st.rerun()
                except rs.RevisionError as e:
                    st.error(str(e))

    if all_cards:
        with st.expander("All flashcards"):
            df = pd.DataFrame([{"Front": c["front"][:80], "Subject": c["subject"], "Next review": c["due_date"],
                                "Last rating": c["last_rating"] or "—", "Reviews": c["review_count"]}
                               for c in all_cards])
            st.dataframe(df, hide_index=True, width="stretch")
            options = {f"{c['id']}: {c['front'][:60]}": c["id"] for c in all_cards}
            chosen = st.selectbox("Delete a flashcard", list(options))
            if st.button("Delete flashcard"):
                rs.delete_flashcard(user["id"], options[chosen])
                st.rerun()


def render(user):
    st.title("Revision Centre")
    incorrect = rs.get_items(user["id"], "incorrect")
    review = rs.get_items(user["id"], "review")
    bookmarks = rs.get_items(user["id"], "bookmark")
    due_cards = rs.get_due_flashcards(user["id"])
    m = st.columns(4)
    m[0].metric("Incorrect to revisit", len(incorrect))
    m[1].metric("Marked for review", len(review))
    m[2].metric("Bookmarked", len(bookmarks))
    m[3].metric("Flashcards due", len(due_cards))

    tab_cards, tab_wrong, tab_review, tab_bm, tab_ch, tab_retake = st.tabs(
        ["Flashcards", "Incorrect answers", "Marked for review", "Bookmarked", "Weak & due chapters",
         "Retake incorrect"])
    with tab_cards:
        _flashcards_tab(user)
    with tab_wrong:
        st.caption("An item is resolved automatically when you answer the question correctly in a later test.")
        _question_list(user, incorrect, "incorrect")
    with tab_review:
        _question_list(user, review, "review")
    with tab_bm:
        _question_list(user, bookmarks, "bookmark")
    with tab_ch:
        _chapters_tab(user)
    with tab_retake:
        ids = rs.incorrect_question_ids(user["id"])
        if not ids:
            empty_state("No incorrect questions to retake.")
        else:
            st.write(f"You have **{len(ids)}** incorrectly answered question(s). Retake them as a separate "
                     f"practice test ({ss.get_settings(user['id'])['minutes_per_question']:g} minutes per question).")
            count = st.number_input("Questions in the retake test", 1, len(ids), min(len(ids), 20))
            if st.button("Start retake test", type="primary"):
                _start_practice(user, question_ids=ids, title="Retake incorrect questions",
                                test_type="Retake incorrect", limit=int(count))
    st.caption(f"Today: {date.today().strftime('%d %b %Y')}")
