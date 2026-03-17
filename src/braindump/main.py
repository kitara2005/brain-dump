"""Brain Dump CLI entry point."""

import typer

from braindump import __version__
from braindump.commands.init_cmd import init
from braindump.commands.note_cmd import note
from braindump.commands.wrap_cmd import wrap
from braindump.commands.resume_cmd import resume

app = typer.Typer(
    name="bd",
    help="Brain Dump — quay lai context nhanh sau khi bo do project",
    no_args_is_help=True,
)


def version_callback(value: bool):
    if value:
        print(f"braindump {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-v", callback=version_callback, is_eager=True,
        help="Hien thi version"
    ),
):
    """Brain Dump — CLI tool giup dev quay lai context nhanh."""
    pass


app.command(name="init", help="Khoi tao project moi")(init)
app.command(name="note", help="Ghi chu nhanh")(note)
app.command(name="wrap", help="Tom tat cuoi session")(wrap)
app.command(name="resume", help="Xem lai context buoi sang")(resume)
