"""Tests for spaced repetition, the study streak and PDF study materials."""

import io
from datetime import date, timedelta

import pytest
from reportlab.pdfgen import canvas

from services import material_service as ms
from services import revision_service as rs
from services import study_service


def test_spaced_repetition_intervals(user_id):
    card = rs.create_flashcard(user_id, "What is NPV?", "PV of inflows minus outflow")
    today = date(2027, 1, 10)
    assert rs.rate_flashcard(user_id, card, "Difficult", today) == today + timedelta(days=1)
    assert rs.rate_flashcard(user_id, card, "Medium", today) == today + timedelta(days=3)
    assert rs.rate_flashcard(user_id, card, "Easy", today) == today + timedelta(days=7)
    assert rs.get_due_flashcards(user_id, today=today + timedelta(days=6)) == []
    assert len(rs.get_due_flashcards(user_id, today=today + timedelta(days=7))) == 1
    with pytest.raises(rs.RevisionError):
        rs.rate_flashcard(user_id, card, "Whatever")


def test_study_streak_and_hours(user_id):
    today = date.today()
    for days_ago in (0, 1, 2, 4):
        study_service.log_study_session(user_id, 30, session_date=today - timedelta(days=days_ago))
    assert study_service.study_streak(user_id) == 3
    assert study_service.total_study_hours(user_id) == 2.0


def _make_pdf(pages):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer)
    for text in pages:
        c.drawString(72, 720, text)
        c.showPage()
    c.save()
    return buffer.getvalue()


def test_pdf_upload_extract_search_and_delete(user_id):
    pdf = _make_pdf(["Working capital is current assets minus current liabilities.",
                     "The operating cycle measures how long cash is tied up in working capital."])
    mid = ms.save_material(user_id, "../../etc/My Notes (v2).pdf", pdf, "WCM notes")
    material = ms.get_material(user_id, mid)
    assert material["page_count"] == 2
    stored_name = material["stored_path"].replace("\\", "/").split("/")[-1]
    assert ".." not in stored_name and " " not in stored_name and stored_name.endswith("My_Notes_v2.pdf")
    hits = ms.search_text(material["extracted_text"], "working capital")
    assert [h["page"] for h in hits] == [1, 2]
    sentences, keywords = ms.keyword_summary(material["extracted_text"])
    assert "working" in keywords or "capital" in keywords
    ms.save_notes(user_id, mid, "Revise the formula")
    assert ms.get_material(user_id, mid)["notes"] == "Revise the formula"
    ms.delete_material(user_id, mid)
    assert ms.get_material(user_id, mid) is None


def test_non_pdf_is_rejected(user_id):
    with pytest.raises(ms.MaterialError):
        ms.save_material(user_id, "evil.pdf", b"MZ this is not a pdf", "x")
