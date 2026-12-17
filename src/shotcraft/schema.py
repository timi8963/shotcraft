"""Pydantic models and YAML loader for Shotcraft storyboards."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CHARACTER_REF_PATTERN = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9_\-\u4e00-\u9fff]+)")
ASPECT_RATIO_PATTERN = re.compile(r"^\d+(?:\.\d+)?:\d+(?:\.\d+)?$")


class ProjectConfig(BaseModel):
    """Top-level project metadata."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, description="Project title.")
    aspect_ratio: str = Field(
        default="16:9",
        description="Target frame aspect ratio (e.g., 16:9, 9:16, 2.39:1).",
    )
    fps: int = Field(default=24, gt=0, le=120, description="Target frame rate.")

    @field_validator("aspect_ratio")
    @classmethod
    def validate_aspect_ratio(cls, value: str) -> str:
        cleaned = value.strip()
        if not ASPECT_RATIO_PATTERN.match(cleaned):
            raise ValueError(
                f"Invalid aspect_ratio '{value}'. Expected format like '16:9', '9:16', or '2.39:1'."
            )
        return cleaned


class CameraDefaults(BaseModel):
    """Default camera settings inherited by shots unless overridden."""

    model_config = ConfigDict(extra="allow")

    lens: str | None = Field(default=None, description="Default lens focal length (e.g., 35mm).")
    aperture: str | None = Field(default=None, description="Default aperture (e.g., f/2.0).")
    movement: str | None = Field(default=None, description="Default camera movement.")


class GlobalStyle(BaseModel):
    """Shared visual style applied across all shots."""

    model_config = ConfigDict(extra="allow")

    lighting: str = Field(default="", description="Global lighting direction.")
    color_grade: str = Field(default="", description="Global color grading look.")
    camera_defaults: CameraDefaults = Field(
        default_factory=CameraDefaults,
        description="Default camera parameters.",
    )


class Shot(BaseModel):
    """Single shot specification in a storyboard."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1, description="Unique shot identifier (e.g., S01).")
    duration: float = Field(..., gt=0, description="Shot duration in seconds.")
    lens: str | None = Field(default=None, description="Optional lens override.")
    aperture: str | None = Field(default=None, description="Optional aperture override.")
    movement: str | None = Field(default=None, description="Optional camera movement override.")
    lighting: str | None = Field(default=None, description="Optional lighting override.")
    color_grade: str | None = Field(default=None, description="Optional color grade override.")
    visual: str = Field(..., min_length=1, description="Visual description; supports @character refs.")
    audio: str | None = Field(default=None, description="Optional audio/SFX/dialogue cue.")

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Shot id cannot be blank.")
        return cleaned

    @field_validator("visual")
    @classmethod
    def validate_visual(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Shot visual description cannot be blank.")
        return cleaned


class ResolvedShot(BaseModel):
    """Shot with global_style defaults merged and @character references expanded."""

    id: str
    duration: float
    lens: str | None = None
    aperture: str | None = None
    movement: str | None = None
    lighting: str = ""
    color_grade: str = ""
    visual: str
    audio: str | None = None
    characters_used: list[str] = Field(default_factory=list)


class Storyboard(BaseModel):
    """Root storyboard schema representing storyboard.yaml."""

    model_config = ConfigDict(extra="forbid")

    project: ProjectConfig
    global_style: GlobalStyle = Field(default_factory=GlobalStyle)
    characters: dict[str, str] = Field(default_factory=dict)
    shots: list[Shot] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_integrity(self) -> Storyboard:
        errors: list[str] = []

        # Check duplicate shot IDs
        seen_ids: set[str] = set()
        for shot in self.shots:
            if shot.id in seen_ids:
                errors.append(f"Duplicate shot id '{shot.id}'.")
            seen_ids.add(shot.id)

        # Check undefined @character references in visual and audio
        for shot in self.shots:
            refs = self.extract_character_refs(shot.visual)
            if shot.audio:
                refs.extend(self.extract_character_refs(shot.audio))
            undefined = sorted({ref for ref in refs if ref not in self.characters})
            if undefined:
                formatted = ", ".join(f"@{name}" for name in undefined)
                errors.append(
                    f"Shot '{shot.id}' references undefined character(s): {formatted}."
                )

        if errors:
            raise ValueError(" ".join(errors))

        return self

    @staticmethod
    def extract_character_refs(text: str) -> list[str]:
        """Extract all @character tokens from text in order of appearance."""
        return CHARACTER_REF_PATTERN.findall(text)

    @property
    def total_duration(self) -> float:
        """Total duration across all shots in seconds."""
        return round(sum(shot.duration for shot in self.shots), 2)

    def expand_characters(self, text: str) -> tuple[str, list[str]]:
        """Replace @character tokens with their full descriptions."""
        used: list[str] = []

        def _replace(match: re.Match[str]) -> str:
            name = match.group(1)
            if name in self.characters:
                if name not in used:
                    used.append(name)
                return self.characters[name].strip()
            return match.group(0)

        expanded = CHARACTER_REF_PATTERN.sub(_replace, text)
        return expanded, used

    def resolve_shot(self, shot: Shot) -> ResolvedShot:
        """Merge global_style defaults with shot-level overrides and expand @character refs."""
        visual_expanded, used_visual = self.expand_characters(shot.visual)
        audio_expanded: str | None = None
        used_audio: list[str] = []
        if shot.audio:
            audio_expanded, used_audio = self.expand_characters(shot.audio)

        used_all = list(dict.fromkeys([*used_visual, *used_audio]))
        defaults = self.global_style.camera_defaults

        return ResolvedShot(
            id=shot.id,
            duration=shot.duration,
            lens=shot.lens or defaults.lens,
            aperture=shot.aperture or defaults.aperture,
            movement=shot.movement or defaults.movement,
            lighting=shot.lighting if shot.lighting is not None else self.global_style.lighting,
            color_grade=(
                shot.color_grade
                if shot.color_grade is not None
                else self.global_style.color_grade
            ),
            visual=visual_expanded,
            audio=audio_expanded,
            characters_used=used_all,
        )

    def resolve_all_shots(self) -> list[ResolvedShot]:
        """Resolve all shots in storyboard order."""
        return [self.resolve_shot(shot) for shot in self.shots]


def load_storyboard(path: Path | str) -> Storyboard:
    """Load and validate a storyboard YAML file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Storyboard file not found: {file_path}")

    raw_text = file_path.read_text(encoding="utf-8")
    try:
        data: Any = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML syntax in '{file_path}': {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Storyboard file '{file_path}' must contain a YAML mapping at the root.")

    return Storyboard.model_validate(data)
