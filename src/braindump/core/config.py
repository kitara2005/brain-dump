"""Config management for Brain Dump — reads/writes ~/.braindump/ directory."""

from __future__ import annotations

import json
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

import tomli_w

# Default config written on first init
_DEFAULT_CONFIG: dict[str, Any] = {
    "llm": {
        "provider": "ollama",
        "model": "qwen2.5:7b",
        "api_key": "",
    },
    "general": {
        "language": "vi",
    },
}


def get_braindump_dir() -> Path:
    """Return ~/.braindump/, creating it (and sub-dirs) if missing."""
    bd_dir = Path.home() / ".braindump"
    bd_dir.mkdir(exist_ok=True)
    (bd_dir / "summaries").mkdir(exist_ok=True)
    (bd_dir / "notes").mkdir(exist_ok=True)
    return bd_dir


# ---------------------------------------------------------------------------
# config.toml
# ---------------------------------------------------------------------------

def load_config() -> dict[str, Any]:
    """Parse ~/.braindump/config.toml; return defaults if file missing."""
    config_path = get_braindump_dir() / "config.toml"
    if not config_path.exists():
        return _DEFAULT_CONFIG.copy()
    try:
        with config_path.open("rb") as fh:
            return tomllib.load(fh)
    except Exception:
        return _DEFAULT_CONFIG.copy()


def save_config(data: dict[str, Any]) -> None:
    """Write data to ~/.braindump/config.toml."""
    config_path = get_braindump_dir() / "config.toml"
    try:
        with config_path.open("wb") as fh:
            tomli_w.dump(data, fh)
    except Exception as exc:
        raise RuntimeError(f"Cannot write config.toml: {exc}") from exc


# ---------------------------------------------------------------------------
# projects.json
# ---------------------------------------------------------------------------

def load_projects() -> dict[str, Any]:
    """Parse ~/.braindump/projects.json; return empty dict if missing."""
    projects_path = get_braindump_dir() / "projects.json"
    if not projects_path.exists():
        return {}
    try:
        with projects_path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_projects(data: dict[str, Any]) -> None:
    """Write data to ~/.braindump/projects.json."""
    projects_path = get_braindump_dir() / "projects.json"
    try:
        with projects_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except Exception as exc:
        raise RuntimeError(f"Cannot write projects.json: {exc}") from exc


def register_project(name: str, path: str) -> None:
    """Add or update a project entry in projects.json."""
    projects = load_projects()
    now = datetime.now().isoformat(timespec="seconds")
    if name not in projects:
        projects[name] = {
            "path": path,
            "last_wrap_at": None,
            "created_at": now,
        }
    else:
        # Update path in case directory moved
        projects[name]["path"] = path
    save_projects(projects)


def get_project(name: str) -> dict[str, Any] | None:
    """Return single project dict by name, or None if not found."""
    return load_projects().get(name)


def find_project_by_cwd(cwd: str) -> tuple[str, dict[str, Any]] | None:
    """Walk up directory tree from cwd, return (name, project) if matched.

    Matches when a registered project path equals cwd or is an ancestor of cwd.
    Returns the deepest match (most specific path) first.
    """
    projects = load_projects()
    cwd_path = Path(cwd).resolve()

    best_name: str | None = None
    best_path: Path | None = None

    for name, info in projects.items():
        project_path = Path(info.get("path", "")).resolve()
        try:
            # Check if cwd is equal to or under project_path
            cwd_path.relative_to(project_path)
        except ValueError:
            continue  # not a parent
        # Prefer longer (more specific) path
        if best_path is None or len(project_path.parts) > len(best_path.parts):
            best_name = name
            best_path = project_path

    if best_name is not None:
        return best_name, projects[best_name]
    return None
