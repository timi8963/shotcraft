"""End-to-end CLI tests for Shotcraft commands."""

import json
from pathlib import Path

from typer.testing import CliRunner

from shotcraft.cli import app

runner = CliRunner()


def test_cli_init_validate_compile_pack_flow(tmp_path: Path) -> None:
    sb_path = tmp_path / "storyboard.yaml"

    # 1. init
    res_init = runner.invoke(app, ["init", "--output", str(sb_path)])
    assert res_init.exit_code == 0, res_init.output
    assert sb_path.exists()

    # init without --force refuses overwrite
    res_init_dup = runner.invoke(app, ["init", "--output", str(sb_path)])
    assert res_init_dup.exit_code == 1

    # 2. validate
    res_val = runner.invoke(app, ["validate", str(sb_path)])
    assert res_val.exit_code == 0, res_val.output
    assert "15.0s" in res_val.output

    # 3. compile (markdown + json)
    res_md = runner.invoke(app, ["compile", str(sb_path), "-t", "flow"])
    assert res_md.exit_code == 0, res_md.output
    assert "FLOW Prompts" in res_md.output
    assert "@aria" not in res_md.output

    res_json = runner.invoke(app, ["compile", str(sb_path), "-t", "sora", "--format", "json"])
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.output)
    assert payload["target"] == "sora"
    assert len(payload["shots"]) == 3

    # 4. pack
    pack_dir = tmp_path / "my_pack"
    res_pack = runner.invoke(app, ["pack", str(sb_path), "--output", str(pack_dir)])
    assert res_pack.exit_code == 0, res_pack.output
    assert (pack_dir / "storyboard.yaml").exists()
    assert (pack_dir / "manifest.json").exists()
    assert (pack_dir / "prompts" / "flow.md").exists()
    assert (pack_dir / "prompts" / "sora.json").exists()
    assert (pack_dir / "prompts" / "kling.md").exists()
    assert (pack_dir / "assets" / "S01" / "S01_v1.mp4.placeholder").exists()
    assert (pack_dir / "assets" / "README.md").exists()


def test_cli_validate_fails_on_undefined_character(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text(
        """
project:
  title: "Broken"
  aspect_ratio: "16:9"
  fps: 24
characters:
  hero: "A lone astronaut"
shots:
  - id: "S01"
    duration: 4
    visual: "@villain stands in the doorway."
""",
        encoding="utf-8",
    )
    res = runner.invoke(app, ["validate", str(bad_yaml)])
    assert res.exit_code == 1
    assert "@villain" in res.output
