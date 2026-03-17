"""Unit tests for braindump.core.git_parser module."""

import subprocess
from datetime import datetime, timedelta

import pytest

from braindump.core.git_parser import (
    detect_project_name,
    SignalDetector,
    classify_status,
    suggest_next_steps,
    parse_commits,
)


def test_detect_project_name_from_folder(tmp_path):
    """Test detect_project_name falls back to folder name."""
    repo = tmp_path / "my-project"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, capture_output=True, check=True)
    name = detect_project_name(str(repo))
    assert name == "my-project"


def test_signal_detector_english_keywords():
    """Test SignalDetector detects English keywords."""
    detector = SignalDetector()
    assert "wip" in detector.detect("WIP: incomplete work")
    assert "error" in detector.detect("fix critical bug")
    assert "test" in detector.detect("add test cases")


def test_signal_detector_vietnamese_keywords():
    """Test SignalDetector detects Vietnamese keywords."""
    detector = SignalDetector()
    assert "wip" in detector.detect("dang lam: authentication")
    assert "incomplete" in detector.detect("chua xong, se hoàn thiện sau")
    assert "blocking" in detector.detect("can hoi team lead")
    assert "error" in detector.detect("loi xay ra khi xu ly")


def test_signal_detector_mixed_keywords():
    """Test SignalDetector with mixed English/Vietnamese."""
    detector = SignalDetector()
    signals = detector.detect("wip: dang lam bug fix")
    assert "wip" in signals
    assert "error" in signals


def test_signal_detector_case_insensitive():
    """Test SignalDetector is case-insensitive."""
    detector = SignalDetector()
    signals1 = detector.detect("WIP")
    signals2 = detector.detect("wip")
    assert signals1 == signals2


def test_signal_detector_no_match():
    """Test SignalDetector returns empty list when no keywords match."""
    detector = SignalDetector()
    signals = detector.detect("merged feature to main branch")
    assert signals == []


def test_classify_status_incomplete_signals():
    """Test classify_status marks wip/incomplete as incomplete."""
    assert classify_status(["wip"]) == "incomplete"
    assert classify_status(["incomplete"]) == "incomplete"
    assert classify_status(["blocking"]) == "incomplete"


def test_classify_status_complete_signals():
    """Test classify_status marks other signals as complete."""
    assert classify_status(["test"]) == "complete"
    assert classify_status(["error"]) == "complete"
    assert classify_status([]) == "complete"


def test_classify_status_mixed_signals():
    """Test classify_status: incomplete takes precedence."""
    signals = ["test", "error", "wip"]
    assert classify_status(signals) == "incomplete"


def test_suggest_next_steps_retry():
    """Test suggest_next_steps suggests backoff for retry signal."""
    commits = [{"message": "retry connection"}]
    signals = [["retry"]]
    suggestions = suggest_next_steps(commits, signals)
    assert "add exponential backoff" in suggestions


def test_suggest_next_steps_test():
    """Test suggest_next_steps suggests test suite for test signal."""
    commits = [{"message": "add tests"}]
    signals = [["test"]]
    suggestions = suggest_next_steps(commits, signals)
    assert "run test suite" in suggestions


def test_suggest_next_steps_wip():
    """Test suggest_next_steps suggests completing WIP."""
    commits = [{"message": "WIP"}]
    signals = [["wip"]]
    suggestions = suggest_next_steps(commits, signals)
    assert "complete WIP commit" in suggestions


def test_suggest_next_steps_blocking():
    """Test suggest_next_steps suggests resolving blocking."""
    commits = [{"message": "blocked"}]
    signals = [["blocking"]]
    suggestions = suggest_next_steps(commits, signals)
    assert "resolve blocking dependency" in suggestions


def test_suggest_next_steps_empty_commits():
    """Test suggest_next_steps returns check notes for empty commits."""
    suggestions = suggest_next_steps([], [])
    assert "check last session notes" in suggestions


def test_suggest_next_steps_multiple_commits():
    """Test suggest_next_steps aggregates signals from all commits."""
    commits = [
        {"message": "retry"},
        {"message": "add test"},
        {"message": "something else"},
    ]
    signals = [["retry"], ["test"], []]
    suggestions = suggest_next_steps(commits, signals)
    assert "add exponential backoff" in suggestions
    assert "run test suite" in suggestions


def test_parse_commits_no_commits(sample_git_repo):
    """Test parse_commits returns empty list when author doesn't match."""
    since = datetime.now() - timedelta(hours=1)
    commits = parse_commits(str(sample_git_repo), since, "nonexistent@test.com")
    assert commits == []  # No commits by this author


def test_parse_commits_with_commits(sample_commit_repo):
    """Test parse_commits retrieves commit data."""
    since = datetime.now() - timedelta(hours=1)
    commits = parse_commits(str(sample_commit_repo), since, "dev@test.com")
    assert len(commits) > 0
    assert all("hash" in c for c in commits)
    assert all("message" in c for c in commits)
    assert all("files" in c for c in commits)


def test_parse_commits_filters_by_author(sample_commit_repo):
    """Test parse_commits filters by author email."""
    since = datetime.now() - timedelta(hours=1)
    commits = parse_commits(str(sample_commit_repo), since, "nonexistent@test.com")
    assert commits == []  # Different author


def test_parse_commits_detects_files(sample_commit_repo):
    """Test parse_commits includes changed files."""
    since = datetime.now() - timedelta(hours=1)
    commits = parse_commits(str(sample_commit_repo), since, "dev@test.com")
    if commits:
        assert "files" in commits[0]
        assert isinstance(commits[0]["files"], list)
