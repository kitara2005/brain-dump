"""Unit tests for braindump.core.config module."""

from pathlib import Path
from unittest.mock import patch

import pytest

from braindump.core.config import (
    get_braindump_dir,
    load_config,
    save_config,
    load_projects,
    save_projects,
    register_project,
    get_project,
    find_project_by_cwd,
)


def test_get_braindump_dir_creates_dirs(tmp_path):
    """Test get_braindump_dir creates ~/.braindump and subdirs."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        bd_dir = get_braindump_dir()
        assert bd_dir == tmp_path / ".braindump"
        assert bd_dir.exists()
        assert (bd_dir / "summaries").exists()
        assert (bd_dir / "notes").exists()


def test_load_config_default_when_missing(tmp_path):
    """Test load_config returns defaults when config.toml missing."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        config = load_config()
        assert config["llm"]["provider"] == "ollama"
        assert config["llm"]["model"] == "qwen2.5:7b"
        assert config["general"]["language"] == "vi"


def test_save_and_load_config(tmp_path):
    """Test save_config and load_config round-trip."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        test_data = {
            "llm": {"provider": "anthropic", "model": "claude-3-haiku", "api_key": "test-key"},
            "general": {"language": "en"},
        }
        save_config(test_data)
        loaded = load_config()
        assert loaded == test_data


def test_load_projects_default_empty(tmp_path):
    """Test load_projects returns {} when projects.json missing."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        projects = load_projects()
        assert projects == {}


def test_register_and_get_project(tmp_path):
    """Test register_project and get_project."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("my-project", str(tmp_path / "my-project"))
        project = get_project("my-project")
        assert project is not None
        assert project["path"] == str(tmp_path / "my-project")
        assert project["last_wrap_at"] is None
        assert "created_at" in project


def test_register_project_updates_existing(tmp_path):
    """Test register_project updates path of existing project."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("proj", "/path/1")
        register_project("proj", "/path/2")
        project = get_project("proj")
        assert project["path"] == "/path/2"


def test_find_project_by_cwd_exact_match(tmp_path):
    """Test find_project_by_cwd with exact path match."""
    proj_dir = tmp_path / "project"
    proj_dir.mkdir()

    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("test-proj", str(proj_dir))
        result = find_project_by_cwd(str(proj_dir))
        assert result is not None
        assert result[0] == "test-proj"
        assert result[1]["path"] == str(proj_dir)


def test_find_project_by_cwd_nested_path(tmp_path):
    """Test find_project_by_cwd with nested subdirectory."""
    proj_dir = tmp_path / "workspace" / "myproject"
    proj_dir.mkdir(parents=True)
    nested = proj_dir / "src" / "components"
    nested.mkdir(parents=True)

    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("myproject", str(proj_dir))
        result = find_project_by_cwd(str(nested))
        assert result is not None
        assert result[0] == "myproject"


def test_find_project_by_cwd_deepest_match(tmp_path):
    """Test find_project_by_cwd prefers deepest (most specific) match."""
    parent_proj = tmp_path / "parent"
    child_proj = tmp_path / "parent" / "child"
    parent_proj.mkdir()
    child_proj.mkdir()

    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("parent-proj", str(parent_proj))
        register_project("child-proj", str(child_proj))
        result = find_project_by_cwd(str(child_proj))
        assert result is not None
        assert result[0] == "child-proj"  # Should match child, not parent


def test_find_project_by_cwd_no_match(tmp_path):
    """Test find_project_by_cwd returns None when no match."""
    unrelated_dir = tmp_path / "unrelated"
    unrelated_dir.mkdir()

    with patch("pathlib.Path.home", return_value=tmp_path):
        register_project("other-proj", str(tmp_path / "other"))
        result = find_project_by_cwd(str(unrelated_dir))
        assert result is None


def test_save_projects_creates_json(tmp_path):
    """Test save_projects creates valid JSON file."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        data = {"proj1": {"path": "/path/1", "created_at": "2026-03-01T00:00:00"}}
        save_projects(data)
        loaded = load_projects()
        assert loaded == data


def test_save_projects_unicode(tmp_path):
    """Test save_projects preserves Vietnamese characters."""
    with patch("pathlib.Path.home", return_value=tmp_path):
        data = {"dự-án": {"path": "/path", "created_at": "2026-03-01T00:00:00"}}
        save_projects(data)
        loaded = load_projects()
        assert "dự-án" in loaded
