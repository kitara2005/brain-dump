"""bd wrap — tom tat cuoi session lam viec."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime

import typer
from rich.console import Console
from rich.panel import Panel

from braindump.core.config import find_project_by_cwd, load_config
from braindump.core.git_parser import build_context_json
from braindump.core.llm_provider import create_provider
from braindump.core.storage import (
    get_last_wrap_time,
    get_unprocessed_notes,
    save_summary,
)
from braindump.prompts.templates import WRAP_PROMPT

console = Console()


def _parse_llm_json(response: str) -> dict | None:
    """Try to extract JSON from LLM response. 4-step chain."""
    # 1. Direct parse
    try:
        return json.loads(response)
    except (json.JSONDecodeError, TypeError):
        pass
    # 2. Extract from ```json ... ``` block
    match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    # 3. Find first {...} block
    match = re.search(r"\{.*\}", response, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


def _rule_based_summary(context: dict, notes: list[dict]) -> dict:
    """Fallback summary when LLM unavailable. Pure rule-based."""
    done = []
    in_progress = []
    for c in context.get("commits", []):
        if c.get("status") == "complete":
            done.append(c["message"])
        else:
            in_progress.append(c["message"])
    return {
        "done": done[:5],
        "in_progress": in_progress[:5],
        "next": context.get("suggestions", []),
        "notes": [n["content"] for n in notes[:5]],
    }


def _display_summary(project: str, summary: dict, branch: str) -> None:
    """Show formatted summary using Rich Panel."""
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    lines = [f"[bold]{project}[/bold] — {now}"]
    if branch:
        lines.append(f"Branch: {branch}")

    if summary.get("done"):
        lines.append(f"[green]✅ Xong:[/green]    {', '.join(summary['done'])}")
    if summary.get("in_progress"):
        lines.append(f"[yellow]⚠️  Do:[/yellow]     {', '.join(summary['in_progress'])}")
    if summary.get("next"):
        lines.append(f"[blue]🔜 Tiep:[/blue]    {', '.join(summary['next'])}")
    if summary.get("notes"):
        lines.append(f"[dim]💡 Notes:[/dim]   {', '.join(summary['notes'])}")

    console.print(Panel("\n".join(lines), title="📝 bd wrap", border_style="cyan"))


def wrap(
    silent: bool = typer.Option(False, "--silent", help="Khong hien output"),
) -> None:
    """Tom tat session lam viec hien tai."""
    # 1. Find project
    result = find_project_by_cwd(os.getcwd())
    if result is None:
        console.print("[red]Khong tim thay project. Chay [bold]bd init[/bold] truoc.[/red]")
        raise typer.Exit(code=1)

    project_name, project_info = result

    # 2. Determine since time (last wrap or project creation)
    since = get_last_wrap_time(project_name)
    if since is None:
        created = project_info.get("created_at")
        since = datetime.fromisoformat(created) if created else datetime(2020, 1, 1)

    repo_path = project_info["path"]

    # 3. Build context from git
    context = build_context_json(repo_path, since)

    # 4. Get unprocessed notes
    notes = get_unprocessed_notes(project_name, since)
    if notes:
        context["notes"] = [n["content"] for n in notes]

    # 5. Try LLM, fallback to rule-based
    summary = None
    try:
        config = load_config()
        llm_config = config.get("llm", {})
        provider = create_provider(llm_config)
        prompt = WRAP_PROMPT.format(context_json=json.dumps(context, ensure_ascii=False, indent=2))
        response = provider.chat(prompt)
        summary = _parse_llm_json(response)
    except Exception:
        pass  # LLM failed, use fallback

    if summary is None:
        summary = _rule_based_summary(context, notes)

    # 6. Save summary
    save_data = {
        **summary,
        "branch": context.get("branch", ""),
        "commits_count": len(context.get("commits", [])),
    }
    save_summary(project_name, save_data)

    # 7. Display
    if not silent:
        _display_summary(project_name, summary, context.get("branch", ""))
