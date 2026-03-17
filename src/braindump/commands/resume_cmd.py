"""bd resume — xem lai context buoi sang."""

from __future__ import annotations

import json
import os
from datetime import datetime

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from braindump.core.config import load_config, load_projects
from braindump.core.git_parser import build_context_json, get_current_branch
from braindump.core.llm_provider import create_provider
from braindump.core.storage import get_last_wrap_time, get_latest_summary
from braindump.prompts.templates import RESUME_SINGLE_PROMPT

console = Console()


def _days_idle(project_info: dict) -> int:
    """Return days since last activity (wrap or creation)."""
    ts_str = project_info.get("last_wrap_at") or project_info.get("created_at")
    if not ts_str:
        return 999
    try:
        last = datetime.fromisoformat(ts_str)
        return (datetime.now() - last).days
    except (ValueError, TypeError):
        return 999


def _urgency_score(project_info: dict, summary: dict | None) -> int:
    """Score = days_idle * 10 + 50 if has incomplete tasks."""
    days = _days_idle(project_info)
    has_incomplete = bool(summary and summary.get("in_progress"))
    return days * 10 + (50 if has_incomplete else 0)


def _idle_label(days: int) -> str:
    """Human-readable idle label."""
    if days == 0:
        return "hom nay"
    if days == 1:
        return "hom qua"
    return f"bo {days} ngay"


def _has_new_commits(repo_path: str, since: datetime | None) -> bool:
    """Quick check if there are commits after since."""
    if since is None:
        return True
    import subprocess
    try:
        result = subprocess.run(
            ["git", "log", f"--since={since.isoformat()}", "--oneline", "-1"],
            cwd=repo_path, capture_output=True, text=True, timeout=5,
        )
        return bool(result.stdout.strip())
    except Exception:
        return False


def _resume_all() -> None:
    """Show all projects sorted by urgency."""
    projects = load_projects()
    if not projects:
        console.print("[yellow]Chua co project nao. Chay [bold]bd init[/bold] truoc.[/yellow]")
        raise typer.Exit(1)

    # Build urgency list
    items = []
    for name, info in projects.items():
        summary = get_latest_summary(name)
        score = _urgency_score(info, summary)
        days = _days_idle(info)
        # Brief description from summary
        brief = ""
        if summary and summary.get("in_progress"):
            brief = f"do: {summary['in_progress'][0]}"
        elif summary and summary.get("next"):
            brief = f"con: {summary['next'][0]}"
        else:
            brief = "chua dong gi"
        items.append((name, days, brief, score))

    items.sort(key=lambda x: x[3], reverse=True)

    today = datetime.now().strftime("%d/%m/%Y")
    lines = [f"[bold]🌅 Sang nay — {today}[/bold]\n"]
    for i, (name, days, brief, _) in enumerate(items, 1):
        idle = _idle_label(days)
        lines.append(f"  {i}. [bold]{name:<15}[/bold] ← {idle:<12} |  {brief}")

    console.print(Panel("\n".join(lines), title="bd resume", border_style="cyan"))


def _resume_single(project_name: str) -> None:
    """Show detailed brief for a single project."""
    projects = load_projects()
    if project_name not in projects:
        console.print(f"[red]Project '{project_name}' khong ton tai.[/red]")
        raise typer.Exit(1)

    info = projects[project_name]
    repo_path = info["path"]
    last_wrap = get_last_wrap_time(project_name)
    summary = get_latest_summary(project_name)

    # Check if summary is stale
    is_stale = summary is None or _has_new_commits(repo_path, last_wrap)

    if is_stale:
        # Slow path: regenerate
        with console.status("Dang tom tat...", spinner="dots"):
            since = last_wrap or datetime.fromisoformat(
                info.get("created_at", "2020-01-01T00:00:00")
            )
            context = build_context_json(repo_path, since)
            # Try LLM for better summary
            try:
                config = load_config()
                provider = create_provider(config.get("llm", {}))
                prompt = RESUME_SINGLE_PROMPT.format(
                    context_json=json.dumps(context, ensure_ascii=False, indent=2)
                )
                # Just use rule-based for speed in resume
            except Exception:
                pass
            # Use latest summary if available, else build from context
            if summary is None:
                summary = {
                    "in_progress": [c["message"] for c in context.get("commits", [])
                                    if c.get("status") == "incomplete"][:3],
                    "next": context.get("suggestions", []),
                    "branch": context.get("branch", ""),
                }

    # Display
    branch = summary.get("branch") or get_current_branch(repo_path)
    days = _days_idle(info)
    last_date = (last_wrap or datetime.now()).strftime("%d/%m/%Y")

    lines = [f"[bold]📋 {project_name}[/bold] — lan cuoi: {last_date}"]
    if branch:
        lines.append(f"Branch: {branch}")
    if summary.get("in_progress"):
        lines.append(f"[yellow]Dang do:[/yellow] {', '.join(summary['in_progress'][:3])}")
    if summary.get("next"):
        lines.append(f"[blue]Tiep:[/blue]    {', '.join(summary['next'][:3])}")
    if summary.get("key_files"):
        lines.append(f"[dim]File can mo:[/dim] {', '.join(summary['key_files'][:3])}")

    console.print(Panel("\n".join(lines), border_style="cyan"))


def resume(
    project: str = typer.Argument(None, help="Ten project cu the"),
) -> None:
    """Xem lai context cua project."""
    if project:
        _resume_single(project)
    else:
        _resume_all()
