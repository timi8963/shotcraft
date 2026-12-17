"""Command-line interface for Shotcraft."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
from pydantic import ValidationError
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from shotcraft import __version__
from shotcraft.compiler import (
    OutputFormat,
    TargetModel,
    compile_storyboard,
    render_json,
    render_markdown,
)
from shotcraft.packager import build_pack, slugify
from shotcraft.schema import Storyboard, load_storyboard
from shotcraft.templates import STARTER_STORYBOARD_YAML

app = typer.Typer(
    name="shotcraft",
    help="Prompt-as-Code CLI for AI Video — validate, compile, and package multi-shot storyboards.",
    no_args_is_help=True,
    add_completion=False,
)

console = Console()
err_console = Console(stderr=True)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"shotcraft {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-V",
        help="Show the Shotcraft version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """Shotcraft — Prompt-as-Code for AI Video."""


def _copy_to_clipboard(text: str) -> tuple[bool, str]:
    """Copy text to the system clipboard using native OS utilities."""
    commands: list[list[str]]
    if sys.platform == "darwin":
        commands = [["pbcopy"]]
    elif sys.platform.startswith("win"):
        commands = [["clip"]]
    else:
        commands = [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]

    for cmd in commands:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text, text=True, check=True)
                return True, cmd[0]
            except subprocess.SubprocessError as exc:
                return False, f"Clipboard command '{cmd[0]}' failed: {exc}"

    return False, "No clipboard utility found (pbcopy / wl-copy / xclip / xsel / clip)."


def _load_or_exit(file: Path) -> Storyboard:
    """Load and validate a storyboard file or exit cleanly with Rich error output."""
    try:
        return load_storyboard(file)
    except FileNotFoundError as exc:
        err_console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc
    except ValidationError as exc:
        err_console.print(f"[bold red]Validation failed for '{file}':[/bold red]")
        for err in exc.errors():
            loc = ".".join(str(part) for part in err["loc"]) or "storyboard"
            err_console.print(f"  [red]•[/red] [bold]{loc}[/bold]: {err['msg']}")
        raise typer.Exit(code=1) from exc
    except ValueError as exc:
        err_console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def init(
    output: Path = typer.Option(
        Path("storyboard.yaml"),
        "--output",
        "-o",
        help="Path to write the starter storyboard YAML file.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Overwrite the file if it already exists.",
    ),
) -> None:
    """Generate an annotated storyboard.yaml template in the current directory."""
    if output.exists() and not force:
        err_console.print(
            f"[bold yellow]Refusing to overwrite existing file:[/bold yellow] {output} "
            "(use --force to overwrite)."
        )
        raise typer.Exit(code=1)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(STARTER_STORYBOARD_YAML, encoding="utf-8")
    console.print(
        Panel.fit(
            f"[bold green]Created[/bold green] [cyan]{output}[/cyan]\n"
            "Next steps:\n"
            f"  1. [bold]shotcraft validate {output}[/bold]\n"
            f"  2. [bold]shotcraft compile {output} -t flow[/bold]",
            title="Shotcraft Init",
            border_style="green",
        )
    )


@app.command()
def validate(
    file: Path = typer.Argument(
        Path("storyboard.yaml"),
        help="Path to the storyboard YAML file.",
    ),
) -> None:
    """Validate storyboard YAML syntax, @character references, and total duration."""
    storyboard = _load_or_exit(file)

    table = Table(title=f"Storyboard Validated: {storyboard.project.title}", show_lines=False)
    table.add_column("Shot", style="cyan", no_wrap=True)
    table.add_column("Duration", justify="right", style="magenta")
    table.add_column("Camera", style="green")
    table.add_column("Characters", style="yellow")

    for resolved in storyboard.resolve_all_shots():
        cam_parts = [p for p in (resolved.lens, resolved.aperture, resolved.movement) if p]
        camera_summary = " · ".join(cam_parts) if cam_parts else "—"
        chars = ", ".join(f"@{c}" for c in resolved.characters_used) if resolved.characters_used else "—"
        table.add_row(resolved.id, f"{resolved.duration}s", camera_summary, chars)

    console.print(table)
    console.print(
        f"[bold green]OK[/bold green] — "
        f"{len(storyboard.shots)} shots | "
        f"Total duration: [bold]{storyboard.total_duration}s[/bold] | "
        f"Format: [bold]{storyboard.project.aspect_ratio} @ {storyboard.project.fps}fps[/bold] | "
        f"Characters defined: [bold]{len(storyboard.characters)}[/bold]"
    )


@app.command("compile")
def compile_cmd(
    file: Path = typer.Argument(
        Path("storyboard.yaml"),
        help="Path to the storyboard YAML file.",
    ),
    target: TargetModel = typer.Option(
        TargetModel.FLOW,
        "--target",
        "-t",
        case_sensitive=False,
        help="Target AI video model adapter: flow, sora, or kling.",
    ),
    output_format: OutputFormat = typer.Option(
        OutputFormat.MARKDOWN,
        "--format",
        "-f",
        case_sensitive=False,
        help="Output format: markdown or json.",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Optional file path to write compiled output.",
    ),
    shot: Optional[str] = typer.Option(
        None,
        "--shot",
        "-s",
        help="Optional single shot ID to compile (e.g., S01).",
    ),
    copy: bool = typer.Option(
        False,
        "--copy",
        "-c",
        help="Copy compiled output to the system clipboard.",
    ),
) -> None:
    """Compile storyboard.yaml into model-specific prompts (flow, sora, or kling)."""
    storyboard = _load_or_exit(file)
    try:
        compiled = compile_storyboard(storyboard, target=target, shot_id=shot)
    except ValueError as exc:
        err_console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    rendered = (
        render_json(compiled)
        if output_format == OutputFormat.JSON
        else render_markdown(compiled)
    )

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        console.print(f"[bold green]Wrote[/bold green] {target.value} prompts to [cyan]{output}[/cyan]")
    else:
        typer.echo(rendered, nl=False)

    if copy:
        ok, detail = _copy_to_clipboard(rendered)
        if ok:
            err_console.print(f"[green]Copied compiled output to clipboard via {detail}.[/green]")
        else:
            err_console.print(f"[yellow]Clipboard copy skipped:[/yellow] {detail}")


@app.command()
def pack(
    file: Path = typer.Argument(
        Path("storyboard.yaml"),
        help="Path to the storyboard YAML file.",
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Directory for the generated project pack (defaults to ./<project-slug>_pack).",
    ),
    target: Optional[list[TargetModel]] = typer.Option(
        None,
        "--target",
        "-t",
        case_sensitive=False,
        help="Target model(s) to include. Repeat -t for multiple; omit to include all models.",
    ),
) -> None:
    """Package compiled prompt sheets, manifest, and asset archive placeholders."""
    storyboard = _load_or_exit(file)
    dest = output_dir or Path(f"{slugify(storyboard.project.title)}_pack")
    result = build_pack(storyboard, source_path=file, output_dir=dest, targets=target)

    target_list = ", ".join(t.value for t in result.targets)
    console.print(
        Panel.fit(
            f"[bold green]Pack created at[/bold green] [cyan]{result.output_dir}[/cyan]\n"
            f"Targets compiled: [bold]{target_list}[/bold]\n"
            f"Prompt files: [bold]{len(result.prompt_files)}[/bold]\n"
            f"Asset placeholders: [bold]{len(result.asset_placeholders)}[/bold] "
            f"(e.g., [cyan]assets/{storyboard.shots[0].id}/{storyboard.shots[0].id}_v1.mp4[/cyan])\n"
            f"Manifest: [cyan]{result.manifest_path}[/cyan]",
            title="Shotcraft Pack",
            border_style="cyan",
        )
    )


if __name__ == "__main__":
    app()
