"""Git parser and signal engine for Brain Dump.

Parses git commits, detects signals from commit messages,
and builds structured JSON context for LLM formatting.
All operations are synchronous.
"""

import subprocess
from datetime import datetime
from pathlib import Path


def _run_git(args: list[str], repo_path: str) -> str:
    """Run git command in repo_path; return stdout or empty string on error."""
    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return ""


def detect_project_name(repo_path: str) -> str:
    """Return project name from git remote URL (strip .git) or folder name."""
    remote = _run_git(["remote", "get-url", "origin"], repo_path)
    if remote:
        # Strip trailing .git and take last path segment
        name = remote.rstrip("/").removesuffix(".git").rstrip("/")
        name = name.split("/")[-1].split(":")[-1]
        if name:
            return name
    return Path(repo_path).name


def get_user_email(repo_path: str) -> str:
    """Return git user.email from local or global config."""
    return _run_git(["config", "user.email"], repo_path)


def get_current_branch(repo_path: str) -> str:
    """Return current branch name; empty string if detached HEAD or no repo."""
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_path)
    return branch if branch != "HEAD" else ""


def get_files_changed(commit_hash: str, repo_path: str) -> list[str]:
    """Return list of files changed in a commit via git diff-tree."""
    output = _run_git(
        ["diff-tree", "--no-commit-id", "-r", "--name-only", commit_hash],
        repo_path,
    )
    return [f for f in output.splitlines() if f] if output else []


def parse_commits(
    repo_path: str,
    since: datetime,
    author_email: str,
) -> list[dict]:
    """Parse commits since `since` by `author_email`; return list of commit dicts."""
    since_str = since.strftime("%Y-%m-%dT%H:%M:%S")
    output = _run_git(
        [
            "log",
            f"--since={since_str}",
            f"--author={author_email}",
            "--format=%H|||%s|||%ai",
        ],
        repo_path,
    )
    if not output:
        return []

    commits = []
    for line in output.splitlines():
        parts = line.split("|||")
        if len(parts) != 3:
            continue
        commit_hash, message, timestamp_str = parts
        files = get_files_changed(commit_hash, repo_path)
        commits.append({
            "hash": commit_hash[:7],
            "message": message.strip(),
            "files": files,
            "timestamp": timestamp_str.strip(),
        })
    return commits


class SignalDetector:
    """Detect signals from commit messages using keyword rules.

    Supports English and Vietnamese keywords.
    """

    # Maps signal name → list of trigger keywords (case-insensitive)
    RULES: dict[str, list[str]] = {
        "wip":        ["wip", "dang lam"],
        "incomplete": ["chua xong", "chua done", "chua hoàn thành"],
        "blocking":   ["can hoi", "blocked", "waiting"],
        "error":      ["loi", "error", "bug", "fix", "broken"],
        "retry":      ["retry", "again", "attempt", "timeout"],
        "test":       ["test", "spec", "failing"],
        "todo":       ["todo", "fixme", "hack", "xxx"],
    }

    def detect(self, message: str) -> list[str]:
        """Return list of signal names triggered by the commit message."""
        msg_lower = message.lower()
        signals = []
        for signal, keywords in self.RULES.items():
            if any(kw in msg_lower for kw in keywords):
                signals.append(signal)
        return signals


_INCOMPLETE_SIGNALS = {"wip", "incomplete", "blocking"}


def classify_status(signals: list[str]) -> str:
    """Return 'incomplete' if any incomplete/wip signal present, else 'complete'."""
    return "incomplete" if any(s in _INCOMPLETE_SIGNALS for s in signals) else "complete"


def suggest_next_steps(commits: list[dict], signals_per_commit: list[list[str]]) -> list[str]:
    """Return rule-based next step suggestions from commit signals."""
    all_signals: set[str] = set()
    all_messages: list[str] = []

    for commit, signals in zip(commits, signals_per_commit):
        all_signals.update(signals)
        all_messages.append(commit.get("message", "").lower())

    suggestions: list[str] = []

    if "retry" in all_signals:
        suggestions.append("add exponential backoff")
    if "test" in all_signals or any("test" in m for m in all_messages):
        suggestions.append("run test suite")
    if "wip" in all_signals or any("wip" in m for m in all_messages):
        suggestions.append("complete WIP commit")
    if "blocking" in all_signals:
        suggestions.append("resolve blocking dependency")
    if not commits:
        suggestions.append("check last session notes")

    return suggestions


def build_context_json(repo_path: str, since: datetime) -> dict:
    """Build structured context dict for LLM formatting.

    Reads user.email from git config internally.
    Returns dict matching PRD output format.
    """
    author_email = get_user_email(repo_path)
    raw_commits = parse_commits(repo_path, since, author_email) if author_email else []

    detector = SignalDetector()
    signals_per_commit: list[list[str]] = []
    enriched_commits: list[dict] = []

    for commit in raw_commits:
        signals = detector.detect(commit["message"])
        signals_per_commit.append(signals)
        enriched_commits.append({
            "hash": commit["hash"],
            "message": commit["message"],
            "files": commit["files"],
            "status": classify_status(signals),
            "signals": signals,
        })

    suggestions = suggest_next_steps(raw_commits, signals_per_commit)

    return {
        "project": detect_project_name(repo_path),
        "since": since.isoformat(),
        "branch": get_current_branch(repo_path),
        "commits": enriched_commits,
        "suggestions": suggestions,
    }
