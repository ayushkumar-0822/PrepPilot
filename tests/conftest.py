"""Shared pytest fixtures. Every test gets its own fresh temporary database."""

import os
import sys

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPPILOT_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("PREPPILOT_UPLOADS", str(tmp_path / "uploads"))
    from database.db_manager import init_db
    init_db()
    return tmp_path / "test.db"


@pytest.fixture
def user_id(db):
    from services.authentication import register_user
    return register_user("Test Student", "student@example.com", "secret123", "secret123", "B.Com", 3)


@pytest.fixture
def demo_user(user_id):
    """A user with the three demo subjects and the sample question bank."""
    from services.subject_service import load_demo_subjects
    load_demo_subjects(user_id)
    return user_id
