"""Unit tests for Shotcraft multi-model prompt compilation."""

import json
from pathlib import Path

import pytest

from shotcraft.compiler import (
    TargetModel,
    compile_storyboard,
    render_json,
    render_markdown,
)
from shotcraft.schema import load_storyboard

EXAMPLE_YAML = Path(__file__).parent.parent / "examples" / "cyberpunk_tea.yaml"


@pytest.mark.parametrize("target", [TargetModel.FLOW, TargetModel.SORA, TargetModel.KLING])
def test_compile_all_targets(target: TargetModel) -> None:
    sb = load_storyboard(EXAMPLE_YAML)
    compiled = compile_storyboard(sb, target=target)

    assert compiled.target == target
    assert compiled.total_duration == 15.0
    assert len(compiled.shots) == 3

    for shot in compiled.shots:
        # Ensure @character placeholders are completely expanded
        assert "@kenji" not in shot.prompt
        assert "@mei" not in shot.prompt
        assert shot.asset_filename == f"{shot.id}_v1.mp4"

    # Character description must appear in S02
    assert "Kenji, a 60-year-old master tea brewer" in compiled.shots[1].prompt


def test_compile_single_shot_filter() -> None:
    sb = load_storyboard(EXAMPLE_YAML)
    compiled = compile_storyboard(sb, target=TargetModel.FLOW, shot_id="S02")

    assert len(compiled.shots) == 1
    assert compiled.shots[0].id == "S02"
    assert compiled.total_duration == 4.0


def test_compile_unknown_shot_raises() -> None:
    sb = load_storyboard(EXAMPLE_YAML)
    with pytest.raises(ValueError, match=r"Shot 'S99' not found"):
        compile_storyboard(sb, target=TargetModel.SORA, shot_id="S99")


def test_render_markdown_and_json() -> None:
    sb = load_storyboard(EXAMPLE_YAML)
    compiled = compile_storyboard(sb, target=TargetModel.KLING)

    md = render_markdown(compiled)
    assert "# Midnight Tea House — KLING Prompts" in md
    assert "## S01 (5.0s) — `S01_v1.mp4`" in md
    assert "Subject & Scene:" in md
    assert "\nCamera:" in compiled.shots[0].prompt
    assert "\nLighting & Color:" in compiled.shots[0].prompt
    assert "\nAudio / Ambience:" in compiled.shots[0].prompt
    assert "\nSpecs:" in compiled.shots[0].prompt

    raw_json = render_json(compiled)
    parsed = json.loads(raw_json)
    assert parsed["project_title"] == "Midnight Tea House"
    assert parsed["target"] == "kling"
    assert len(parsed["shots"]) == 3
