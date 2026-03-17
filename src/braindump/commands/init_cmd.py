"""bd init — khoi tao project moi cho Brain Dump."""

from __future__ import annotations

import subprocess
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from braindump.core.config import (
    get_braindump_dir,
    load_projects,
    register_project,
    save_config,
)
from braindump.core.git_parser import detect_project_name
from braindump.core.llm_provider import (
    MODEL_OPTIONS,
    OllamaProvider,
    get_ram_gb,
    recommend_model,
)

console = Console()


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

def _is_git_repo(path: str) -> bool:
    """Return True if path is inside a git repository."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            cwd=path,
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False


def _has_git_remote(path: str) -> bool:
    """Return True if git remote 'origin' exists."""
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=path,
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False


# ---------------------------------------------------------------------------
# LLM setup flow
# ---------------------------------------------------------------------------

def _show_model_menu(ram_gb: float, recommended_model: str) -> str | None:
    """Display model selection menu; return chosen Ollama model name or None for API key."""
    ram_display = f"{int(ram_gb)}GB"
    recommended_name = next(
        (m["name"] for m in MODEL_OPTIONS if m["model"] == recommended_model),
        "Qwen 2.5 7B",
    )
    console.print(f"\n  Detected: [bold]{ram_display} RAM[/bold]")
    console.print(f"  Recommended: [bold]{recommended_name}[/bold]\n")
    console.print("  Chon model:")

    for i, opt in enumerate(MODEL_OPTIONS, 1):
        is_rec = opt["model"] == recommended_model
        marker = ">" if is_rec else " "
        rec_flag = " recommended [green]✓[/green]" if is_rec else ""
        desc = opt["desc"] + rec_flag
        console.print(
            f"  {marker} {i}. {opt['name']:<14} — {desc:<30} ({opt['ram']})"
        )
    console.print("    5. Tu nhap ten model khac")
    console.print("    s. Skip, dung API key thay the\n")

    choice = Prompt.ask("  Chon", default=str(
        next((i for i, o in enumerate(MODEL_OPTIONS, 1) if o["model"] == recommended_model), 3)
    ))

    if choice.strip().lower() == "s":
        return None

    if choice.strip() == "5":
        custom = Prompt.ask("  Nhap ten model").strip()
        return custom if custom else recommended_model

    try:
        idx = int(choice.strip()) - 1
        if 0 <= idx < len(MODEL_OPTIONS):
            return MODEL_OPTIONS[idx]["model"]
    except ValueError:
        pass

    console.print("[yellow]  Lua chon khong hop le, dung model recommended.[/yellow]")
    return recommended_model


def _setup_api_key() -> dict:
    """Prompt for API provider and key; return config dict."""
    provider = Prompt.ask("  Provider", choices=["anthropic", "openai"], default="anthropic")
    api_key = Prompt.ask("  API key", password=True)
    return {"provider": provider, "model": "", "api_key": api_key}


def _pull_model_with_spinner(model: str) -> None:
    """Pull Ollama model with a Rich spinner."""
    with console.status(f"  Pulling {model}...", spinner="dots"):
        try:
            OllamaProvider.pull_model(model)
        except subprocess.CalledProcessError as exc:
            console.print(f"[red]  Loi khi pull model: {exc}[/red]")
            raise typer.Exit(1)


def _run_llm_setup() -> dict:
    """Interactive LLM setup; return config dict for llm section."""
    ram_gb = get_ram_gb()
    recommended = recommend_model(ram_gb)

    installed = OllamaProvider.is_installed()
    running = OllamaProvider.is_available() if installed else False

    if not installed:
        console.print("\n  [yellow]Ollama chua duoc cai dat.[/yellow]")
        console.print("  Cai Ollama tai: https://ollama.ai\n")
        use_api = Prompt.ask("  Dung API key thay the?", choices=["y", "n"], default="y")
        if use_api == "y":
            llm_cfg = _setup_api_key()
        else:
            console.print("[yellow]  Bo qua cau hinh LLM. Chay 'ollama serve' roi chay 'bd init' lai.[/yellow]")
            raise typer.Exit(0)
    elif not running:
        console.print("\n  [yellow]Ollama da cai nhung chua chay. Chay 'ollama serve' truoc.[/yellow]\n")
        use_api = Prompt.ask("  Dung API key thay the?", choices=["y", "n"], default="y")
        if use_api == "y":
            llm_cfg = _setup_api_key()
        else:
            console.print("[yellow]  Bo qua cau hinh LLM. Chay 'ollama serve' roi chay 'bd init' lai.[/yellow]")
            raise typer.Exit(0)
    else:
        chosen_model = _show_model_menu(ram_gb, recommended)
        if chosen_model is None:
            llm_cfg = _setup_api_key()
        else:
            local_models = OllamaProvider.list_models()
            if chosen_model not in local_models:
                _pull_model_with_spinner(chosen_model)
            llm_cfg = {"provider": "ollama", "model": chosen_model, "api_key": ""}

    return llm_cfg


# ---------------------------------------------------------------------------
# Name collision helper
# ---------------------------------------------------------------------------

def _unique_project_name(base: str, existing: dict) -> str:
    """Append numeric suffix if base name already registered for a different path."""
    if base not in existing:
        return base
    suffix = 2
    while f"{base}-{suffix}" in existing:
        suffix += 1
    return f"{base}-{suffix}"


# ---------------------------------------------------------------------------
# Main command
# ---------------------------------------------------------------------------

def init() -> None:
    """Khoi tao Brain Dump cho project hien tai."""
    cwd = str(Path.cwd())

    # Step 1 — git check
    is_git = _is_git_repo(cwd)
    has_remote = _has_git_remote(cwd) if is_git else False

    if not is_git:
        console.print("[yellow]  Canh bao: thu muc nay khong phai git repo. Dung ten thu muc.[/yellow]")

    # Step 2 — detect project name
    raw_name = detect_project_name(cwd)
    source = "git remote" if has_remote else "folder name"
    console.print(f"\n  Detected project: [bold]{raw_name}[/bold] (from {source})")

    override = Prompt.ask("  Ten project", default=raw_name)
    project_name = override.strip() or raw_name

    # Handle name collision
    projects = load_projects()
    if project_name in projects and projects[project_name]["path"] != cwd:
        project_name = _unique_project_name(project_name, projects)
        console.print(f"  [yellow]Ten bi trung, doi thanh: {project_name}[/yellow]")

    # Step 3 — re-init check
    already_init = project_name in projects and projects[project_name]["path"] == cwd
    if already_init:
        confirm = Prompt.ask(
            f"  Project '[bold]{project_name}[/bold]' da duoc khoi tao. Khoi tao lai?",
            choices=["y", "n"],
            default="n",
        )
        if confirm != "y":
            console.print("[yellow]  Huy bo.[/yellow]")
            raise typer.Exit(0)

    # Step 4 — LLM setup (only if config.toml missing)
    config_path = get_braindump_dir() / "config.toml"
    llm_cfg: dict | None = None

    if not config_path.exists():
        llm_cfg = _run_llm_setup()
        config_data = {
            "llm": llm_cfg,
            "general": {"language": "vi"},
        }
        save_config(config_data)
        console.print("\n  [green]Config da luu vao ~/.braindump/config.toml[/green]")
    else:
        console.print("  [dim]Config da ton tai — bo qua cau hinh LLM.[/dim]")

    # Step 5 — register project
    register_project(project_name, cwd)

    # Step 6 — success panel
    summary_lines = [f"Project: [bold]{project_name}[/bold]", f"Path:    {cwd}"]
    if llm_cfg:
        if llm_cfg.get("provider") == "ollama":
            summary_lines.append(f"Model:   {llm_cfg.get('model', '')}")
        else:
            summary_lines.append(f"Provider: {llm_cfg.get('provider', '')}")

    console.print(Panel(
        "\n".join(summary_lines),
        title="[green]Done! Brain Dump da duoc khoi tao[/green]",
        expand=False,
    ))
