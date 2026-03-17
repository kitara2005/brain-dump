"""Storage layer for Brain Dump — summaries & notes CRUD under ~/.braindump/."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from braindump.core.config import get_braindump_dir, load_projects, save_projects


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _summaries_dir(project: str) -> Path:
    """Return summaries/{project}/ path, creating it if missing."""
    path = get_braindump_dir() / "summaries" / project
    path.mkdir(parents=True, exist_ok=True)
    return path


def _notes_dir(project: str) -> Path:
    """Return notes/{project}/ path, creating it if missing."""
    path = get_braindump_dir() / "notes" / project
    path.mkdir(parents=True, exist_ok=True)
    return path


def _ts_filename() -> str:
    """ISO timestamp safe for filenames (colons replaced with dashes)."""
    return datetime.now().strftime("%Y%m%dT%H%M%S")


def _read_json(path: Path) -> dict[str, Any] | None:
    """Read a JSON file; return None on any error."""
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _write_json(path: Path, data: dict[str, Any]) -> None:
    """Write data to a JSON file; raise RuntimeError on failure."""
    try:
        with path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except Exception as exc:
        raise RuntimeError(f"Cannot write {path}: {exc}") from exc


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------

def save_summary(project: str, summary_dict: dict[str, Any]) -> Path:
    """Write summary to summaries/{project}/{timestamp}.json.

    Also updates projects.json last_wrap_at timestamp.
    Returns the written file path.
    """
    ts = datetime.now().isoformat(timespec="seconds")
    summary_dict = {**summary_dict, "project": project, "timestamp": ts}

    filename = _ts_filename() + ".json"
    dest = _summaries_dir(project) / filename
    _write_json(dest, summary_dict)

    # Update last_wrap_at in projects.json
    try:
        projects = load_projects()
        if project in projects:
            projects[project]["last_wrap_at"] = ts
            save_projects(projects)
    except Exception:
        pass  # Non-fatal — summary already saved

    return dest


def get_latest_summary(project: str) -> dict[str, Any] | None:
    """Return most recent summary dict for project, or None if none exist."""
    summary_dir = _summaries_dir(project)
    files = sorted(summary_dir.glob("*.json"), reverse=True)
    for f in files:
        data = _read_json(f)
        if data is not None:
            return data
    return None


def get_last_wrap_time(project: str) -> datetime | None:
    """Return last_wrap_at for project from projects.json, or None."""
    try:
        projects = load_projects()
        raw = projects.get(project, {}).get("last_wrap_at")
        if raw:
            return datetime.fromisoformat(raw)
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

def save_note(project: str, content: str, category: str = "general") -> Path:
    """Write note to notes/{project}/{timestamp}.json.

    Returns the written file path.
    """
    ts = datetime.now().isoformat(timespec="seconds")
    note_data: dict[str, Any] = {
        "project": project,
        "timestamp": ts,
        "content": content,
        "category": category,
    }
    filename = _ts_filename() + ".json"
    dest = _notes_dir(project) / filename
    _write_json(dest, note_data)
    return dest


def get_unprocessed_notes(project: str, since: datetime) -> list[dict[str, Any]]:
    """Return all notes for project created after `since` datetime."""
    notes_dir = _notes_dir(project)
    results: list[dict[str, Any]] = []
    for f in sorted(notes_dir.glob("*.json")):
        data = _read_json(f)
        if data is None:
            continue
        try:
            note_ts = datetime.fromisoformat(data["timestamp"])
            if note_ts > since:
                results.append(data)
        except (KeyError, ValueError):
            continue
    return results


def list_all_notes(project: str) -> list[dict[str, Any]]:
    """Return all notes for project, sorted oldest-first."""
    notes_dir = _notes_dir(project)
    results: list[dict[str, Any]] = []
    for f in sorted(notes_dir.glob("*.json")):
        data = _read_json(f)
        if data is not None:
            results.append(data)
    return results
