"""Multi-model prompt compiler for Shotcraft storyboards."""

from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel

from shotcraft.schema import ResolvedShot, Storyboard

ADAPTERS_DIR = Path(__file__).parent / "adapters"


class TargetModel(str, Enum):
    """Supported AI video generation target models."""

    FLOW = "flow"
    SORA = "sora"
    KLING = "kling"


class OutputFormat(str, Enum):
    """Supported compile output formats."""

    MARKDOWN = "markdown"
    JSON = "json"


class CompiledShot(BaseModel):
    """A single compiled shot ready for a target video model."""

    id: str
    target: TargetModel
    duration: float
    prompt: str
    audio: str | None = None
    characters_used: list[str]
    asset_filename: str


class CompiledStoryboard(BaseModel):
    """Compiled result for an entire storyboard targeting one model."""

    project_title: str
    aspect_ratio: str
    fps: int
    target: TargetModel
    total_duration: float
    shots: list[CompiledShot]


def _get_jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(ADAPTERS_DIR)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _normalize_prompt(text: str) -> str:
    """Clean extra blank lines while preserving intentional line breaks."""
    lines = [line.strip() for line in text.strip().splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned


def compile_shot(
    storyboard: Storyboard,
    resolved_shot: ResolvedShot,
    target: TargetModel,
    env: Environment | None = None,
) -> CompiledShot:
    """Compile a single resolved shot using the target model's Jinja2 adapter."""
    jinja_env = env or _get_jinja_env()
    template = jinja_env.get_template(f"{target.value}.j2")
    rendered = template.render(
        project=storyboard.project,
        global_style=storyboard.global_style,
        shot=resolved_shot,
    )
    return CompiledShot(
        id=resolved_shot.id,
        target=target,
        duration=resolved_shot.duration,
        prompt=_normalize_prompt(rendered),
        audio=resolved_shot.audio,
        characters_used=resolved_shot.characters_used,
        asset_filename=f"{resolved_shot.id}_v1.mp4",
    )


def compile_storyboard(
    storyboard: Storyboard,
    target: TargetModel,
    shot_id: str | None = None,
) -> CompiledStoryboard:
    """Compile a storyboard (or a single shot) for a specific target model."""
    env = _get_jinja_env()
    resolved_shots = storyboard.resolve_all_shots()

    if shot_id is not None:
        resolved_shots = [s for s in resolved_shots if s.id == shot_id]
        if not resolved_shots:
            available = ", ".join(s.id for s in storyboard.shots)
            raise ValueError(f"Shot '{shot_id}' not found. Available shots: {available}.")

    compiled_shots = [
        compile_shot(storyboard, resolved, target, env=env) for resolved in resolved_shots
    ]
    total_duration = round(sum(s.duration for s in compiled_shots), 2)

    return CompiledStoryboard(
        project_title=storyboard.project.title,
        aspect_ratio=storyboard.project.aspect_ratio,
        fps=storyboard.project.fps,
        target=target,
        total_duration=total_duration,
        shots=compiled_shots,
    )


def render_markdown(compiled: CompiledStoryboard) -> str:
    """Format a compiled storyboard as human-readable Markdown."""
    lines: list[str] = [
        f"# {compiled.project_title} — {compiled.target.value.upper()} Prompts",
        "",
        (
            f"- **Target Model**: `{compiled.target.value}`"
            f" | **Aspect Ratio**: `{compiled.aspect_ratio}`"
            f" | **FPS**: `{compiled.fps}`"
            f" | **Shots**: `{len(compiled.shots)}`"
            f" | **Total Duration**: `{compiled.total_duration}s`"
        ),
        "",
    ]

    for shot in compiled.shots:
        lines.append(f"## {shot.id} ({shot.duration}s) — `{shot.asset_filename}`")
        lines.append("")
        lines.append("```text")
        lines.append(shot.prompt)
        lines.append("```")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_json(compiled: CompiledStoryboard) -> str:
    """Format a compiled storyboard as pretty-printed JSON."""
    payload: dict[str, Any] = compiled.model_dump(mode="json")
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
