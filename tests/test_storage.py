"""Unit tests for braindump.core.storage module."""

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from braindump.core.storage import (
    save_summary,
    get_latest_summary,
    get_last_wrap_time,
    save_note,
    get_unprocessed_notes,
    list_all_notes,
)


def test_save_summary_creates_file(tmp_path):
    """Test save_summary creates JSON file with timestamp."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        summary = {"done": ["task1"], "in_progress": ["task2"]}
        path = save_summary("test-proj", summary)
        assert path.exists()
        assert path.suffix == ".json"
        assert "summaries/test-proj" in str(path)


def test_get_latest_summary(tmp_path):
    """Test get_latest_summary returns most recent summary."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        save_summary("test-proj", {"version": 1})
        save_summary("test-proj", {"version": 2})
        latest = get_latest_summary("test-proj")
        assert latest is not None
        assert latest["version"] == 2


def test_get_latest_summary_empty_project(tmp_path):
    """Test get_latest_summary returns None when no summaries."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        result = get_latest_summary("nonexistent-proj")
        assert result is None


def test_get_last_wrap_time_updates_projects(tmp_path):
    """Test save_summary updates last_wrap_at in projects.json."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        from braindump.core.config import register_project
        register_project("proj", str(tmp_path / "proj"))

        save_summary("proj", {"test": "data"})
        wrap_time = get_last_wrap_time("proj")
        assert wrap_time is not None
        assert isinstance(wrap_time, datetime)


def test_save_note_creates_file(tmp_path):
    """Test save_note creates JSON file."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        path = save_note("test-proj", "Test note content", "bug")
        assert path.exists()
        assert "notes/test-proj" in str(path)


def test_save_note_default_category(tmp_path):
    """Test save_note uses default category 'general'."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        path = save_note("test-proj", "Some note")
        note = __read_json(path)
        assert note["category"] == "general"


def test_save_note_custom_category(tmp_path):
    """Test save_note preserves custom category."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        path = save_note("proj", "Bug found", "bug")
        note = __read_json(path)
        assert note["category"] == "bug"


def test_get_unprocessed_notes_filters_by_time(tmp_path):
    """Test get_unprocessed_notes returns only notes after since time."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        now = datetime.now()
        past = now - timedelta(hours=2)

        # Create mock notes with specific timestamps (can't directly set, so use manual approach)
        notes_dir = tmp_path / ".braindump" / "notes" / "proj"
        notes_dir.mkdir(parents=True, exist_ok=True)

        # Note from past (should be filtered out)
        old_time = (past - timedelta(minutes=1)).isoformat(timespec="seconds")
        (notes_dir / "old_note.json").write_text(
            f'{{"timestamp": "{old_time}", "content": "old note"}}'
        )

        # Note from recent (should be included)
        recent_time = (now + timedelta(minutes=1)).isoformat(timespec="seconds")
        (notes_dir / "recent_note.json").write_text(
            f'{{"timestamp": "{recent_time}", "content": "recent note"}}'
        )

        result = get_unprocessed_notes("proj", now)
        assert len(result) == 1
        assert result[0]["content"] == "recent note"


def test_list_all_notes_returns_all(tmp_path):
    """Test list_all_notes returns all notes for project."""
    import json
    import time
    from braindump.core.config import get_braindump_dir
    with patch("pathlib.Path.home", return_value=tmp_path):
        # Create notes with distinct timestamps manually to ensure they're saved
        notes_dir = get_braindump_dir() / "notes" / "proj"
        notes_dir.mkdir(parents=True, exist_ok=True)

        for i, content in enumerate(["Note 1", "Note 2", "Note 3"]):
            ts = (datetime.now() + timedelta(seconds=i)).isoformat(timespec="seconds")
            note_data = {
                "project": "proj",
                "timestamp": ts,
                "content": content,
                "category": "general",
            }
            (notes_dir / f"note_{i}.json").write_text(
                json.dumps(note_data, ensure_ascii=False)
            )

        notes = list_all_notes("proj")
        assert len(notes) == 3


def test_list_all_notes_empty(tmp_path):
    """Test list_all_notes returns empty list when no notes."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        notes = list_all_notes("nonexistent-proj")
        assert notes == []


def test_save_note_unicode_content(tmp_path):
    """Test save_note preserves Vietnamese characters."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        content = "Lỗi xảy ra khi xử lý dữ liệu tiếng Việt"
        path = save_note("proj", content)
        note = __read_json(path)
        assert note["content"] == content


def test_save_summary_includes_metadata(tmp_path):
    """Test save_summary adds project and timestamp to data."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        path = save_summary("my-proj", {"custom": "field"})
        summary = __read_json(path)
        assert summary["project"] == "my-proj"
        assert "timestamp" in summary
        assert summary["custom"] == "field"


def __read_json(path: Path) -> dict:
    """Helper to read JSON file."""
    import json
    with path.open() as f:
        return json.load(f)
