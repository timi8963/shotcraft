"""Project packager for `shotcraft pack`."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from pydantic import BaseModel

from shotcraft.compiler import (
    TargetModel,
    compile_storyboard,
    render_json,
    render_markdown,
)
from shotcraft.schema import Storyboard


class PackResult(BaseModel):
    """Summary of generated project pack artifacts."""

    output_dir: Path
    targets: list[TargetModel]
    prompt_files: list[Path]
    asset_placeholders: list[Path]
    manifest_path: Path


def slugify(text: str) -> str:
    """Convert a project title into a filesystem-safe directory slug."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "storyboard-pack"


def build_pack(
    storyboard: Storyboard,
    source_path: Path,
    output_dir: Path,
    targets: list[TargetModel] | None = None,
) -> PackResult:
    """Create a local production package with compiled prompts and asset placeholders."""
    selected_targets = targets or [TargetModel.FLOW, TargetModel.SORA, TargetModel.KLING]

    prompts_dir = output_dir / "prompts"
    assets_dir = output_dir / "assets"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Copy source storyboard.yaml into pack root
    if source_path.exists():
        shutil.copy2(source_path, output_dir / "storyboard.yaml")

    # Compile prompts for each selected target
    prompt_files: list[Path] = []
    for target in selected_targets:
        compiled = compile_storyboard(storyboard, target=target)
        md_path = prompts_dir / f"{target.value}.md"
        json_path = prompts_dir / f"{target.value}.json"
        md_path.write_text(render_markdown(compiled), encoding="utf-8")
        json_path.write_text(render_json(compiled), encoding="utf-8")
        prompt_files.extend([md_path, json_path])

    # Build per-shot asset archive directories and placeholder files
    asset_placeholders: list[Path] = []
    shot_manifest: list[dict[str, object]] = []
    checklist_lines: list[str] = [
        f"# Asset Archive Checklist — {storyboard.project.title}",
        "",
        "Place rendered clips in the corresponding shot folders using the suggested filenames:",
        "",
        "| Shot | Duration | Expected Clip | Status |",
        "| --- | --- | --- | --- |",
    ]

    for shot in storyboard.shots:
        shot_dir = assets_dir / shot.id
        shot_dir.mkdir(parents=True, exist_ok=True)
        expected_clip = f"{shot.id}_v1.mp4"
        placeholder = shot_dir / f"{expected_clip}.placeholder"
        placeholder.write_text(
            f"Placeholder for {expected_clip}\n"
            f"Shot ID: {shot.id}\n"
            f"Duration: {shot.duration}s\n"
            f"Replace this file with your rendered video clip ({expected_clip}).\n",
            encoding="utf-8",
        )
        asset_placeholders.append(placeholder)
        shot_manifest.append(
            {
                "id": shot.id,
                "duration": shot.duration,
                "expected_asset": f"assets/{shot.id}/{expected_clip}",
            }
        )
        checklist_lines.append(
            f"| `{shot.id}` | {shot.duration}s | `assets/{shot.id}/{expected_clip}` | `[ ]` |"
        )

    checklist_lines.append("")
    (assets_dir / "README.md").write_text("\n".join(checklist_lines), encoding="utf-8")

    # Write manifest.json
    manifest = {
        "project": storyboard.project.model_dump(mode="json"),
        "total_duration": storyboard.total_duration,
        "shot_count": len(storyboard.shots),
        "targets": [t.value for t in selected_targets],
        "shots": shot_manifest,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return PackResult(
        output_dir=output_dir,
        targets=selected_targets,
        prompt_files=prompt_files,
        asset_placeholders=asset_placeholders,
        manifest_path=manifest_path,
    )
