"""Performance Analytics page - interactive Plotly charts calculated from the student's real data."""

from datetime import date

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services import analytics_service as an
from services import subject_service as ss
from services import question_service as qs
from views.components import empty_state, metric_card, style_figure


def render(user):
    uid = user["id"]
    st.title("Performance Analytics")

    subject_names = sorted(set([s["name"] for s in ss.get_subjects(uid)] + qs.get_question_subjects(uid)))
    c1, c2 = st.columns([1, 1.4])
    subject_choice = c1.selectbox("Subject", ["All subjects"] + subject_names)
    subject = None if subject_choice == "All subjects" else subject_choice
    default_start, default_end = an.default_range(date.today())
    picked = c2.date_input("Date range", value=(default_start, default_end), max_value=date.today())
    if not isinstance(picked, (tuple, list)) or len(picked) != 2:
        st.info("Choose both a start and an end date.")
        return
    start, end = picked

    scores = an.subject_scores(uid, start, end, subject)
    trend = an.score_trend(uid, start, end, subject)
    chapters = an.chapter_accuracy(uid, start, end, subject)

    # ---- Strongest / weakest -------------------------------------------------
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        metric_card("Tests in range", len(trend) if not trend.empty else 0)
    with m2:
        metric_card("Average score", f"{trend['Score %'].mean():.0f}%" if not trend.empty else "—")
    if not scores.empty:
        best, worst = scores.iloc[0], scores.iloc[-1]
        with m3:
            metric_card("Strongest subject", best["subject"], f"{best['Average %']:.0f}% average")
        with m4:
            metric_card("Weakest subject", worst["subject"], f"{worst['Average %']:.0f}% average")
    else:
        with m3:
            metric_card("Strongest subject", "—")
        with m4:
            metric_card("Weakest subject", "—")

    st.markdown("### Mock test performance")
    if trend.empty:
        empty_state("No mock tests in this range yet. Take a mock test to see score trends, subject averages "
                    "and chapter accuracy here.")
    else:
        left, right = st.columns(2)
        with left:
            fig = px.line(trend, x="Test #", y="Score %", markers=True, title="Score improvement over time",
                          hover_data={"Date": "|%d %b %Y %H:%M"}, range_y=[min(0, trend["Score %"].min()), 105])
            fig.update_xaxes(dtick=1)
            st.plotly_chart(style_figure(fig), theme=None)
        with right:
            fig = px.bar(scores, x="subject", y="Average %", title="Subject-wise average marks (%)",
                         text="Average %", range_y=[0, 100], labels={"subject": ""})
            fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
            st.plotly_chart(style_figure(fig), theme=None)
        fig = px.bar(chapters, x="Accuracy %", y="chapter", color="subject", orientation="h",
                     title="Chapter-wise accuracy", range_x=[0, 100], labels={"chapter": "", "subject": "Subject"},
                     hover_data=["questions", "correct"], text="Accuracy %")
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
        fig.add_vline(x=60, line_dash="dot", line_color="#B91C1C", annotation_text="weak below 60%")
        st.plotly_chart(style_figure(fig, 120 + 32 * len(chapters)), theme=None)

    st.markdown("### Study habits")
    hours = an.daily_hours(uid, start, end, subject)
    left, right = st.columns(2)
    with left:
        if hours.empty:
            empty_state("No study time logged in this range.")
        else:
            fig = px.bar(hours, x="Date", y="Hours", color="subject", title="Daily study hours",
                         labels={"subject": "Subject"})
            st.plotly_chart(style_figure(fig), theme=None)
    with right:
        matrix = an.consistency_matrix(uid, start, end, subject)
        if hours.empty:
            empty_state("The weekly consistency heatmap appears once you log study time.")
        else:
            fig = go.Figure(go.Heatmap(z=matrix.values, x=list(matrix.columns), y=list(matrix.index),
                                       colorscale=[[0, "#F1F5F9"], [1, "#4F46E5"]],
                                       hovertemplate="Week of %{x}, %{y}: %{z:.1f} h<extra></extra>",
                                       colorbar=dict(title="Hours")))
            fig.update_layout(title="Weekly study consistency")
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(style_figure(fig), theme=None)

    st.markdown("### Syllabus and sessions")
    left, right = st.columns(2)
    with left:
        syllabus = an.syllabus_status(uid, subject)
        if syllabus.empty:
            empty_state("Add chapters to track syllabus completion.")
        else:
            total = syllabus["est_hours"].sum()
            done = (syllabus["est_hours"] * syllabus["completion_pct"] / 100).sum()
            fig = go.Figure(go.Pie(labels=["Completed", "Remaining"], values=[done, max(0, total - done)], hole=0.6,
                                   marker_colors=["#15803D", "#E5E7EB"], sort=False,
                                   hovertemplate="%{label}: %{value:.1f} h<extra></extra>"))
            fig.update_layout(title="Syllabus completion (by study hours)",
                              annotations=[dict(text=f"{100 * done / total:.0f}%", showarrow=False,
                                                font_size=22)])
            st.plotly_chart(style_figure(fig), theme=None)
    with right:
        outcomes = an.session_outcomes(uid, start, end, subject)
        if outcomes.empty:
            empty_state("No completed or missed planner sessions in this range.")
        else:
            colours = {"completed": "#15803D", "missed": "#B91C1C"}
            fig = go.Figure(go.Pie(labels=outcomes["status"].str.capitalize(), values=outcomes["sessions"], hole=0.6,
                                   marker_colors=[colours[s] for s in outcomes["status"]], sort=False))
            fig.update_layout(title="Completed vs missed study sessions")
            st.plotly_chart(style_figure(fig), theme=None)

    if not syllabus.empty:
        by_subject = syllabus.assign(done=syllabus["est_hours"] * syllabus["completion_pct"] / 100) \
            .groupby("subject")[["est_hours", "done"]].sum().reset_index()
        by_subject["Completion %"] = (100 * by_subject["done"] / by_subject["est_hours"]).round(1)
        fig = px.bar(by_subject, x="subject", y="Completion %", title="Syllabus completion by subject",
                     range_y=[0, 100], text="Completion %", labels={"subject": ""})
        fig.update_traces(marker_color="#15803D", texttemplate="%{text:.0f}%")
        st.plotly_chart(style_figure(fig, 280), theme=None)
