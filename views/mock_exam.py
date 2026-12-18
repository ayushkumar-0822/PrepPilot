"""Mock Exams page: test setup, the computer-based exam screen, results and history."""

from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from services import exam_engine as ex
from services import question_service as qs
from services import revision_service as rs
from views.components import badge, empty_state, flash, style_figure
from services.subject_service import get_settings
from views.forms import NEGATIVE_CHOICES, fraction_label
from views.study_planner import show_proposal_panel

OPTIONS = ["A", "B", "C", "D"]


# ---------------------------------------------------------------------------
# Test setup
# ---------------------------------------------------------------------------
def _start(user, questions, test_type, title, duration, negative, subject, chapters, difficulty, fraction):
    try:
        ex.create_test(user["id"], questions, test_type, title, duration, negative, subject, chapters, difficulty,
                       negative_fraction=fraction)
        st.session_state.pop("pending_exam_config", None)
        st.session_state.pop("result_test_id", None)
        st.rerun()
    except ex.ExamError as e:
        st.error(str(e))


def _setup(user):
    subjects = qs.get_question_subjects(user["id"])
    if not subjects:
        empty_state("Your question bank is empty. Add or import questions in the Question Bank first.")
        return

    st.subheader("Start a new mock test")
    test_type = st.radio("Test type", ["Subject-wise", "Chapter-wise", "Full syllabus", "Custom practice"],
                         horizontal=True, key="mx_type")
    c1, c2 = st.columns(2)
    subject, chapters = None, None
    if test_type != "Full syllabus":
        subject = c1.selectbox("Subject", subjects, key="mx_subject")
        all_chapters = qs.get_question_chapters(user["id"], subject)
        if test_type == "Chapter-wise":
            chapters = c2.multiselect("Chapters", all_chapters, default=all_chapters[:1], key="mx_chapters")
        elif test_type == "Custom practice":
            chapters = c2.multiselect("Chapters (leave empty for all)", all_chapters, key="mx_chapters_c") or None
    c3, c4, c5, c6 = st.columns(4)
    if test_type == "Custom practice":
        difficulty = c3.selectbox("Difficulty", ["Mixed", "Easy", "Medium", "Hard"], key="mx_diff")
    else:
        difficulty = c3.selectbox("Difficulty", ["Mixed"], disabled=True, key="mx_diff_fixed",
                                  help="Choose a difficulty level with the Custom practice test type.")
    available = len(qs.get_questions(user["id"], subject, chapters, difficulty))
    settings = get_settings(user["id"])
    num = c4.number_input("Number of questions", 1, 200,
                          min(int(settings["default_num_questions"]), max(1, available)), key="mx_num")
    duration = c5.number_input("Duration (minutes)", 1, 600,
                               max(1, int(round(num * settings["minutes_per_question"]))), key="mx_dur",
                               help=f"Suggested: {settings['minutes_per_question']:g} min per question "
                                    "(change the default in Settings → Timers & tests).")
    negative = c6.checkbox("Negative marking", key="mx_neg", value=False)
    fraction = settings["negative_fraction"]
    if negative:
        labels = list(NEGATIVE_CHOICES)
        default_index = next((i for i, v in enumerate(NEGATIVE_CHOICES.values()) if abs(v - fraction) < 1e-6), 0)
        fraction = NEGATIVE_CHOICES[c6.selectbox("Wrong answer deducts", labels, index=default_index,
                                                 key="mx_neg_frac")]
    st.caption(f"{available} question(s) available for these choices.")

    if test_type == "Chapter-wise" and not chapters:
        st.warning("Choose at least one chapter.")
        return

    title_parts = {"Full syllabus": "Full syllabus test", "Subject-wise": f"{subject} - subject test",
                   "Chapter-wise": f"{subject} - {', '.join(chapters or [])}",
                   "Custom practice": f"{subject} - custom practice"}
    title = title_parts[test_type]

    if st.button("Start test", type="primary"):
        try:
            questions = ex.select_questions(user["id"], int(num), subject, chapters, difficulty)
            _start(user, questions, test_type, title, int(duration), negative, subject, chapters, difficulty,
                   fraction)
        except ex.InsufficientQuestionsError as e:
            st.session_state["pending_exam_config"] = dict(
                test_type=test_type, title=title, duration=int(duration), negative=negative, fraction=fraction,
                subject=subject,
                chapters=chapters, difficulty=difficulty, available=e.available, requested=e.requested)
        except ex.ExamError as e:
            st.error(str(e))

    pending = st.session_state.get("pending_exam_config")
    if pending:
        st.warning(f"Only {pending['available']} question(s) match your choices but you asked for "
                   f"{pending['requested']}. Add more questions in the Question Bank, or start with the available "
                   "ones.")
        if pending["available"] > 0 and st.button(f"Start with {pending['available']} question(s)"):
            questions = ex.select_questions(user["id"], pending["available"], pending["subject"],
                                            pending["chapters"], pending["difficulty"])
            _start(user, questions, pending["test_type"], pending["title"], pending["duration"],
                   pending["negative"], pending["subject"], pending["chapters"], pending["difficulty"],
                   pending["fraction"])


# ---------------------------------------------------------------------------
# The exam screen
# ---------------------------------------------------------------------------
def _still_running(user_id, test_id):
    """Widget callbacks can fire once more after submission; ignore them quietly then."""
    test = ex.get_test(user_id, test_id)
    return bool(test) and test["status"] == "in_progress"


def _save_answer_cb(user_id, test_id, q_order, key):
    if not _still_running(user_id, test_id):
        return
    choice = st.session_state.get(key)
    try:
        ex.save_answer(user_id, test_id, q_order, choice)
    except ex.ExamError as e:
        flash("warning", str(e))


def _save_review_cb(user_id, test_id, q_order, key):
    if not _still_running(user_id, test_id):
        return
    try:
        ex.set_review_flag(user_id, test_id, q_order, st.session_state.get(key, False))
    except ex.ExamError as e:
        flash("warning", str(e))


def _clear_cb(user_id, test_id, q_order, key):
    st.session_state[key] = None
    _save_answer_cb(user_id, test_id, q_order, key)


def _goto_cb(test_id, index):
    st.session_state[f"cur_{test_id}"] = index


def _finish(user, test_id, auto):
    ex.submit_test(user["id"], test_id, auto=auto)       # returns False if already submitted (no duplicate)
    st.session_state["result_test_id"] = test_id


@st.fragment(run_every=1)
def _timer(user, test_id):
    """Re-runs every second on its own. The remaining time always comes from the stored deadline."""
    test = ex.get_test(user["id"], test_id)
    if not test or test["status"] != "in_progress":
        st.rerun()
        return
    remaining = ex.seconds_remaining(test)
    if remaining <= 0:
        _finish(user, test_id, auto=True)
        flash("warning", "Time is up - your test was submitted automatically.")
        st.rerun()
        return
    css = "pp-timer pp-timer-warn" if remaining <= 60 else "pp-timer"
    st.markdown(f"<div class='pp-card'><div class='pp-metric-label' style='text-align:center'>Time remaining</div>"
                f"<div class='{css}'>{remaining // 3600:02d}:{(remaining % 3600) // 60:02d}:{remaining % 60:02d}"
                f"</div></div>", unsafe_allow_html=True)


def _exam_screen(user, test):
    test_id = test["id"]
    questions = ex.get_questions_for_attempt(user["id"], test_id)   # no correct answers in here
    total = len(questions)
    cur_key = f"cur_{test_id}"
    st.session_state.setdefault(cur_key, 0)
    index = min(st.session_state[cur_key], total - 1)
    q = questions[index]

    st.title(test["title"])
    st.caption(f"{test['test_type']} · {total} questions · {test['duration_min']} minutes"
               + (f" · negative marking on (−{fraction_label(test['negative_fraction'])} of the question's marks)"
                  if test["negative_marking"] else ""))

    main, side = st.columns([2.6, 1])
    with side:
        _timer(user, test_id)
        answered = sum(1 for x in questions if x["selected_option"])
        flagged = sum(1 for x in questions if x["marked_review"])
        st.markdown(badge(f"{answered} answered", "green") + badge(f"{flagged} for review", "amber")
                    + badge(f"{total - answered} left", "grey"), unsafe_allow_html=True)
        st.markdown("**Question navigation**")
        per_row = 4
        for start in range(0, total, per_row):
            cols = st.columns(per_row)
            for offset, item in enumerate(questions[start:start + per_row]):
                i = start + offset
                label = str(i + 1)
                if item["marked_review"]:
                    label += "⚑"
                elif item["selected_option"]:
                    label += "✓"
                cols[offset].button(label, key=f"nav_{test_id}_{i}", on_click=_goto_cb, args=(test_id, i),
                                    type="primary" if i == index else "secondary", width="stretch")
        st.caption("✓ answered · ⚑ marked for review")

    with main:
        with st.container(border=True):
            st.markdown(f"**Question {index + 1} of {total}** "
                        f"<span class='pp-muted'>· {q['subject']} — {q['chapter']} · {q['marks']:g} mark(s)</span>",
                        unsafe_allow_html=True)
            st.markdown(f"#### {q['question_text']}")
            ans_key = f"ans_{test_id}_{q['q_order']}"
            if ans_key not in st.session_state:
                st.session_state[ans_key] = q["selected_option"]
            st.radio("Choose one answer", OPTIONS, key=ans_key, index=None,
                     format_func=lambda letter: f"{letter}.  {q['option_' + letter.lower()]}",
                     on_change=_save_answer_cb, args=(user["id"], test_id, q["q_order"], ans_key))
            rev_key = f"rev_{test_id}_{q['q_order']}"
            if rev_key not in st.session_state:
                st.session_state[rev_key] = bool(q["marked_review"])
            st.checkbox("Mark for review", key=rev_key, on_change=_save_review_cb,
                        args=(user["id"], test_id, q["q_order"], rev_key))

        c1, c2, c3, _ = st.columns([1, 1, 1, 2])
        c1.button("← Previous", on_click=_goto_cb, args=(test_id, max(0, index - 1)), disabled=index == 0,
                  width="stretch")
        c2.button("Next →", on_click=_goto_cb, args=(test_id, min(total - 1, index + 1)),
                  disabled=index == total - 1, width="stretch")
        c3.button("Clear answer", on_click=_clear_cb, args=(user["id"], test_id, q["q_order"], ans_key),
                  width="stretch")

        st.markdown("---")
        unanswered = total - answered
        with st.popover("Submit test"):
            if unanswered:
                st.warning(f"You have {unanswered} unanswered question(s).")
            if flagged:
                st.info(f"{flagged} question(s) are marked for review.")
            st.write("Once submitted, answers cannot be changed.")
            if st.button("Confirm submission", type="primary", key=f"confirm_submit_{test_id}"):
                _finish(user, test_id, auto=False)
                st.rerun()


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
def _fmt_seconds(seconds):
    seconds = int(seconds or 0)
    return f"{seconds // 60}m {seconds % 60:02d}s"


def render_result(user, test_id, show_proposal=True):
    result = ex.get_result(user["id"], test_id)
    if not result:
        st.error("Result not found.")
        return
    test = result["test"]
    st.subheader(test["title"])
    st.caption(f"Submitted {test['submitted_at'].replace('T', ' ')}"
               + (" · auto-submitted when time expired" if test["auto_submitted"] else ""))

    m = st.columns(6)
    m[0].metric("Marks", f"{test['marks_obtained']:g} / {test['total_marks']:g}")
    m[1].metric("Percentage", f"{test['percentage']:.1f}%")
    m[2].metric("Accuracy", f"{test['accuracy']:.1f}%", help="Correct ÷ attempted questions")
    m[3].metric("Correct / Incorrect", f"{test['correct_count']} / {test['incorrect_count']}")
    m[4].metric("Unattempted", test["unattempted_count"])
    m[5].metric("Time taken", _fmt_seconds(test["time_taken_sec"]))

    try:
        # Imported here so the rest of the app still opens if ReportLab is missing or the wrong version
        from services import report_generator
        pdf = report_generator.build_test_report(user, result)
        st.download_button("Download PDF performance report", pdf, f"preppilot_test_{test_id}.pdf",
                           "application/pdf")
    except ImportError:
        st.warning("PDF reports need a ReportLab version that matches your Python. In the terminal run:  "
                   "pip install --force-reinstall -r requirements.txt  and restart the app.")

    if show_proposal:
        show_proposal_panel(user, key_prefix=f"res_{test_id}")

    chapters = pd.DataFrame(result["chapters"])
    left, right = st.columns([1.3, 1])
    with left:
        fig = px.bar(chapters, x="accuracy", y="chapter", orientation="h", title="Chapter-wise accuracy (%)",
                     range_x=[0, 100], labels={"accuracy": "Accuracy %", "chapter": ""}, text="accuracy")
        fig.update_traces(marker_color=["#B91C1C" if a < 60 else "#B45309" if a < 75 else "#15803D"
                                        for a in chapters["accuracy"]], texttemplate="%{text:.0f}%",
                          textposition="outside", cliponaxis=False)
        st.plotly_chart(style_figure(fig, 80 + 45 * len(chapters)), theme=None)
    with right:
        st.dataframe(chapters.rename(columns={"subject": "Subject", "chapter": "Chapter", "questions": "Qs",
                                              "correct": "Correct", "incorrect": "Wrong",
                                              "unattempted": "Skipped", "marks_obtained": "Marks",
                                              "accuracy": "Accuracy %"})[
                         ["Chapter", "Qs", "Correct", "Wrong", "Skipped", "Marks", "Accuracy %"]],
                     hide_index=True, width="stretch")

    st.markdown("#### Answer review")
    show = st.radio("Show", ["All", "Incorrect", "Unattempted", "Correct"], horizontal=True,
                    key=f"review_filter_{test_id}")
    bookmarks = rs.bookmarked_ids(user["id"])
    for a in result["answers"]:
        state = "Correct" if a["is_correct"] == 1 else "Incorrect" if a["is_correct"] == 0 else "Unattempted"
        if show != "All" and show != state:
            continue
        icon = {"Correct": "✅", "Incorrect": "❌", "Unattempted": "⏺"}[state]
        with st.expander(f"{icon} Q{a['q_order']}. {a['question_text'][:110]}"):
            st.markdown(f"**{a['question_text']}**")
            for letter in OPTIONS:
                text = a["option_" + letter.lower()]
                tags = []
                if letter == a["correct_option"]:
                    tags.append("**correct answer**")
                if letter == a["selected_option"]:
                    tags.append("your answer")
                st.markdown(f"{letter}. {text}" + (f"  ← {', '.join(tags)}" if tags else ""))
            st.markdown(f"Selected: **{a['selected_option'] or 'not attempted'}** · Correct: "
                        f"**{a['correct_option']}** · Marks awarded: **{a['marks_awarded']:g}**")
            st.info(a["explanation"] or "No explanation provided.")
            if a["question_id"]:
                if a["question_id"] in bookmarks:
                    st.caption("★ Bookmarked")
                elif st.button("Bookmark this question", key=f"bm_res_{test_id}_{a['q_order']}"):
                    rs.add_bookmark(user["id"], a["question_id"])
                    st.rerun()


def _history(user):
    history = ex.get_test_history(user["id"])
    st.subheader("Previous results")
    if not history:
        empty_state("No completed tests yet.")
        return
    df = pd.DataFrame([{
        "Date": h["submitted_at"][:16].replace("T", " "), "Test": h["title"], "Type": h["test_type"],
        "Score": f"{h['marks_obtained']:g}/{h['total_marks']:g}", "Percentage": h["percentage"],
        "Accuracy": h["accuracy"], "Questions": h["num_questions"],
    } for h in history])
    event = st.dataframe(df, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key="history_table")
    rows = event.selection.rows if event and event.selection else []
    if rows:
        st.markdown("---")
        render_result(user, history[rows[0]]["id"], show_proposal=False)
    else:
        st.caption("Select a test to see its full review and download its PDF report.")


def render(user):
    active = ex.get_active_test(user["id"])
    if active:
        if ex.seconds_remaining(active) <= 0:
            _finish(user, active["id"], auto=True)
            st.rerun()
        _exam_screen(user, active)
        return

    st.title("Mock Exams")
    result_id = st.session_state.get("result_test_id")
    if result_id:
        st.success("Test submitted. Here are your results.")
        if st.button("← Back to mock exams"):
            st.session_state.pop("result_test_id", None)
            st.rerun()
        render_result(user, result_id)
        return

    tab_new, tab_history = st.tabs(["New test", "Previous results"])
    with tab_new:
        _setup(user)
    with tab_history:
        _history(user)
