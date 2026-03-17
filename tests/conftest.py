"""Pytest fixtures for Brain Dump tests."""

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest


@pytest.fixture
def tmp_braindump_dir(tmp_path, monkeypatch):
    """Create isolated tmp braindump dir and monkeypatch Path.home()."""
    bd_dir = tmp_path / ".braindump"
    bd_dir.mkdir()
    (bd_dir / "summaries").mkdir()
    (bd_dir / "notes").mkdir()

    # Monkeypatch Path.home() to use tmp_path
    from unittest.mock import patch
    with patch("pathlib.Path.home", return_value=tmp_path):
        yield bd_dir


@pytest.fixture
def sample_project_data(tmp_path):
    """Create sample project data for testing."""
    return {
        "test-project": {
            "path": str(tmp_path / "test-project"),
            "last_wrap_at": None,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        },
        "another-project": {
            "path": str(tmp_path / "another-project"),
            "last_wrap_at": datetime(2026, 3, 1).isoformat(timespec="seconds"),
            "created_at": datetime(2026, 1, 1).isoformat(timespec="seconds"),
        },
    }


@pytest.fixture
def sample_git_repo(tmp_path):
    """Create a mock git repo with sample commits."""
    repo = tmp_path / "test-repo"
    repo.mkdir()

    # Initialize repo
    subprocess.run(["git", "init"], cwd=repo, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)

    # Create initial commit
    (repo / "README.md").write_text("# Test Project\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo, check=True)

    return repo


@pytest.fixture
def sample_commit_repo(tmp_path):
    """Create repo with various commit types for testing signal detection."""
    repo = tmp_path / "signal-repo"
    repo.mkdir()

    subprocess.run(["git", "init"], cwd=repo, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "dev@test.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Dev"], cwd=repo, check=True)

    # Commit messages with various signals
    messages = [
        "initial setup",
        "WIP: refactor auth module",
        "fix bug in parser",
        "dang lam: incomplete feature",
        "test: add unit tests",
        "can: waiting for API response",
    ]

    for i, msg in enumerate(messages):
        (repo / f"file{i}.txt").write_text(f"content {i}\n")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-m", msg], cwd=repo, check=True)

    return repo
