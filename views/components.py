"""Small reusable UI helpers shared by all pages."""

from html import escape

import streamlit as st

PAGES = ["Dashboard", "Study Planner", "Subjects & Syllabus", "Mock Exams", "Question Bank",
         "Performance Analytics", "Revision Centre", "Study Timer", "Study Materials", "Settings"]

CHART_COLORS = ["#4F46E5", "#0EA5E9", "#15803D", "#B45309", "#B91C1C", "#7C3AED", "#0F766E"]


def go_to(page):
    """Callback for quick-navigation buttons."""
    st.session_state["nav"] = page


def navigate_to(page):
    """Switch page from inside normal page code (not a callback). The sidebar picks it up on the next run."""
    st.session_state["pending_nav"] = page
    st.rerun()


def nav_button(label, page, key, **kwargs):
    st.button(label, key=key, on_click=go_to, args=(page,), **kwargs)


def metric_card(label, value, note=""):
    st.markdown(
        f"<div class='pp-card'><div class='pp-metric-label'>{escape(label)}</div>"
        f"<div class='pp-metric-value'>{escape(str(value))}</div>"
        f"<div class='pp-metric-note'>{escape(note)}</div></div>",
        unsafe_allow_html=True)


def badge(text, colour="grey"):
    return f"<span class='pp-badge pp-{colour}'>{escape(str(text))}</span>"


def days_badge(days_left):
    if days_left < 0:
        return badge("Exam over", "grey")
    if days_left == 0:
        return badge("Exam today", "red")
    if days_left <= 7:
        return badge(f"{days_left} days left", "red")
    if days_left <= 21:
        return badge(f"{days_left} days left", "amber")
    return badge(f"{days_left} days left", "green")


def status_badge(status):
    colours = {"completed": "green", "pending": "indigo", "missed": "red", "proposed": "amber"}
    return badge(status.capitalize(), colours.get(status, "grey"))


def flash_messages():
    """Show messages stored before a st.rerun()."""
    for kind, text in st.session_state.pop("flash", []):
        getattr(st, kind)(text)


def flash(kind, text):
    st.session_state.setdefault("flash", []).append((kind, text))


def empty_state(text):
    st.markdown(f"<div class='pp-card pp-muted'>{escape(text)}</div>", unsafe_allow_html=True)


def style_figure(fig, height=320):
    fig.update_layout(
        height=height, margin=dict(l=10, r=30, t=50, b=10), title_x=0,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#1E2A44"), colorway=CHART_COLORS,
        legend=dict(orientation="h", yanchor="bottom", y=-0.3),
    )
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="#E5E7EB", automargin=True)
    return fig
