"""
Queries for the Performance Analytics page. Every function is limited to one user
and returns a pandas DataFrame (empty when there is no data yet).
"""

from datetime import timedelta

import pandas as pd

from database.db_manager import fetch_all


def _answers(user_id, start, end, subject=None):
    sql = ("SELECT t.id AS test_id, t.submitted_at, a.subject, a.chapter, a.marks, a.marks_awarded, a.is_correct "
           "FROM mock_test_answers a JOIN mock_tests t ON t.id = a.mock_test_id "
           "WHERE t.user_id = ? AND t.status = 'submitted' AND date(t.submitted_at) BETWEEN ? AND ?")
    params = [user_id, start.isoformat(), end.isoformat()]
    if subject:
        sql += " AND a.subject = ?"
        params.append(subject)
    return pd.DataFrame(fetch_all(sql, params))


def subject_scores(user_id, start, end, subject=None):
    df = _answers(user_id, start, end, subject)
    if df.empty:
        return df
    grouped = df.groupby("subject").agg(marks=("marks", "sum"), obtained=("marks_awarded", "sum"),
                                        questions=("marks", "size"),
                                        correct=("is_correct", lambda s: (s == 1).sum())).reset_index()
    grouped["Average %"] = (100 * grouped["obtained"] / grouped["marks"]).round(1)
    grouped["Accuracy %"] = (100 * grouped["correct"] / grouped["questions"]).round(1)
    return grouped.sort_values("Average %", ascending=False)


def score_trend(user_id, start, end, subject=None):
    df = _answers(user_id, start, end, subject)
    if df.empty:
        return df
    trend = df.groupby(["test_id", "submitted_at"]).agg(marks=("marks", "sum"),
                                                        obtained=("marks_awarded", "sum")).reset_index()
    trend["Score %"] = (100 * trend["obtained"] / trend["marks"]).round(1)
    trend["Date"] = pd.to_datetime(trend["submitted_at"])
    trend = trend.sort_values("Date")
    trend["Test #"] = range(1, len(trend) + 1)
    return trend


def chapter_accuracy(user_id, start, end, subject=None):
    df = _answers(user_id, start, end, subject)
    if df.empty:
        return df
    grouped = df.groupby(["subject", "chapter"]).agg(questions=("marks", "size"),
                                                     correct=("is_correct", lambda s: (s == 1).sum())).reset_index()
    grouped["Accuracy %"] = (100 * grouped["correct"] / grouped["questions"]).round(1)
    return grouped.sort_values("Accuracy %")


def daily_hours(user_id, start, end, subject=None):
    sql = ("SELECT session_date, COALESCE(subject_name, 'General') AS subject, SUM(duration_min) AS minutes "
           "FROM study_sessions WHERE user_id = ? AND session_date BETWEEN ? AND ?")
    params = [user_id, start.isoformat(), end.isoformat()]
    if subject:
        sql += " AND subject_name = ?"
        params.append(subject)
    df = pd.DataFrame(fetch_all(sql + " GROUP BY session_date, subject", params))
    if not df.empty:
        df["Hours"] = (df["minutes"] / 60).round(2)
        df["Date"] = pd.to_datetime(df["session_date"])
    return df


def consistency_matrix(user_id, start, end, subject=None):
    """Hours per (week, weekday) for a heatmap, including days with zero study."""
    df = daily_hours(user_id, start, end, subject)
    days = pd.date_range(start, end, freq="D")
    totals = df.groupby("Date")["Hours"].sum() if not df.empty else pd.Series(dtype=float)
    frame = pd.DataFrame({"Date": days})
    frame["Hours"] = frame["Date"].map(totals).fillna(0)
    frame["Weekday"] = frame["Date"].dt.day_name().str[:3]
    frame["Week of"] = (frame["Date"] - pd.to_timedelta(frame["Date"].dt.weekday, unit="D")).dt.strftime("%d %b")
    matrix = frame.pivot_table(index="Weekday", columns="Week of", values="Hours", aggfunc="sum", sort=False)
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return matrix.reindex([d for d in order if d in matrix.index])


def syllabus_status(user_id, subject=None):
    sql = ("SELECT s.name AS subject, c.name AS chapter, c.est_hours, c.completion_pct FROM chapters c "
           "JOIN subjects s ON s.id = c.subject_id WHERE s.user_id = ?")
    params = [user_id]
    if subject:
        sql += " AND s.name = ?"
        params.append(subject)
    return pd.DataFrame(fetch_all(sql, params))


def session_outcomes(user_id, start, end, subject=None):
    sql = ("SELECT ss.status, COUNT(*) AS sessions, SUM(ss.duration_min) AS minutes FROM study_schedules ss "
           "JOIN subjects s ON s.id = ss.subject_id WHERE ss.user_id = ? AND ss.status IN ('completed', 'missed') "
           "AND ss.session_date BETWEEN ? AND ?")
    params = [user_id, start.isoformat(), end.isoformat()]
    if subject:
        sql += " AND s.name = ?"
        params.append(subject)
    return pd.DataFrame(fetch_all(sql + " GROUP BY ss.status", params))


def default_range(today, days=30):
    return today - timedelta(days=days - 1), today
