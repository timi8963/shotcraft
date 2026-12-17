"""Unit tests for Shotcraft Pydantic schema and YAML validation."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from shotcraft.schema import Storyboard, load_storyboard


def _sample_data() -> dict:
    return {
        "project": {
            "title": "Test Film",
            "aspect_ratio": "16:9",
            "fps": 24,
        },
        "global_style": {
            "lighting": "Soft overcast daylight",
            "color_grade": "Natural filmic grade",
            "camera_defaults": {
                "lens": "35mm",
                "aperture": "f/2.0",
                "movement": "Slow push-in",
            },
        },
        "characters": {
            "aria": "Aria, a courier in a cyan rain jacket",
            "林风": "林风，身穿黑色风衣的摄影师",
        },
        "shots": [
            {
                "id": "S01",
                "duration": 5,
                "visual": "@aria walks down the street.",
                "audio": "Rain on pavement",
            },
            {
                "id": "S02",
                "duration": 4.5,
                "lens": "85mm",
                "movement": "Static close-up",
                "visual": "@林风 smiles at @aria.",
            },
        ],
    }


def test_valid_storyboard_and_total_duration() -> None:
    sb = Storyboard.model_validate(_sample_data())
    assert sb.total_duration == 9.5
    assert len(sb.shots) == 2


def test_resolve_shot_inherits_and_overrides_defaults() -> None:
    sb = Storyboard.model_validate(_sample_data())
    s1 = sb.resolve_shot(sb.shots[0])
    s2 = sb.resolve_shot(sb.shots[1])

    # S01 inherits all camera_defaults
    assert s1.lens == "35mm"
    assert s1.aperture == "f/2.0"
    assert s1.movement == "Slow push-in"
    assert s1.visual == "Aria, a courier in a cyan rain jacket walks down the street."
    assert s1.characters_used == ["aria"]

    # S02 overrides lens & movement while inheriting aperture, and expands CJK + ASCII refs
    assert s2.lens == "85mm"
    assert s2.aperture == "f/2.0"
    assert s2.movement == "Static close-up"
    assert "林风，身穿黑色风衣的摄影师" in s2.visual
    assert "Aria, a courier in a cyan rain jacket" in s2.visual
    assert s2.characters_used == ["林风", "aria"]


def test_undefined_character_reference_raises_validation_error() -> None:
    data = _sample_data()
    data["shots"][0]["visual"] = "@ghost enters the frame."
    with pytest.raises(ValidationError, match=r"@ghost"):
        Storyboard.model_validate(data)


def test_duplicate_shot_id_raises_validation_error() -> None:
    data = _sample_data()
    data["shots"][1]["id"] = "S01"
    with pytest.raises(ValidationError, match=r"Duplicate shot id 'S01'"):
        Storyboard.model_validate(data)


def test_invalid_aspect_ratio_raises_validation_error() -> None:
    data = _sample_data()
    data["project"]["aspect_ratio"] = "widescreen"
    with pytest.raises(ValidationError, match=r"Invalid aspect_ratio"):
        Storyboard.model_validate(data)


def test_load_storyboard_invalid_yaml_syntax(tmp_path: Path) -> None:
    bad_file = tmp_path / "broken.yaml"
    bad_file.write_text("project:\n  title: [unclosed\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"Invalid YAML syntax"):
        load_storyboard(bad_file)


def test_load_example_storyboard() -> None:
    example_path = Path(__file__).parent.parent / "examples" / "cyberpunk_tea.yaml"
    sb = load_storyboard(example_path)
    assert sb.project.title == "Midnight Tea House"
    assert sb.total_duration == 15.0
