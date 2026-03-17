"""bd note — ghi chu nhanh, tu dong phan loai theo keyword."""

from __future__ import annotations

import os
import sys

import typer
from rich.console import Console

from braindump.core.config import find_project_by_cwd
from braindump.core.storage import save_note

console = Console()

# Keyword → category mapping; checked in order (first match wins)
_KEYWORD_RULES: list[tuple[str, list[str]]] = [
    ("bug",  ["bug", "loi", "fix", "broken", "crash"]),
    ("todo", ["can", "nen", "phai", "todo", "task"]),
    ("idea", ["idea", "nen co", "thu", "experiment"]),
]


def _classify(content: str) -> str:
    """Return category string based on keyword presence in content."""
    lower = content.lower()
    for category, keywords in _KEYWORD_RULES:
        if any(kw in lower for kw in keywords):
            return category
    return "observation"


def note(
    content: str = typer.Argument(..., help="Noi dung ghi chu"),
) -> None:
    """Capture suy nghi nhanh bat cu luc nao."""
    # Detect project from current working directory
    result = find_project_by_cwd(os.getcwd())
    if result is None:
        console.print(
            "[red]Khong tim thay project. Chay [bold]bd init[/bold] trong thu muc du an truoc.[/red]"
        )
        raise typer.Exit(code=1)

    project_name, _ = result
    category = _classify(content)

    try:
        save_note(project_name, content, category)
    except RuntimeError as exc:
        console.print(f"[red]Loi khi luu ghi chu: {exc}[/red]")
        raise typer.Exit(code=1)

    console.print(f"[green]✓ saved → {project_name} [{category}][/green]")
