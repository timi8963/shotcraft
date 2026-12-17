# Shotcraft

**Prompt-as-Code for AI Video.**

Shotcraft is a lightweight, Git-friendly Python CLI for managing multi-shot AI video storyboards in structured YAML (`storyboard.yaml`) and compiling them into model-ready prompts for **Google Flow (Veo)**, **OpenAI Sora**, and **Kling AI**.

## Why Prompt-as-Code?

Writing multi-shot AI video prompts in scattered docs or chat histories breaks character consistency, makes camera/style iterations tedious, and loses version history. Shotcraft treats your storyboard like source code:

- **Single source of truth**: Define `project` specs, `global_style` defaults, reusable `@character` tokens, and per-shot overrides in one clean `storyboard.yaml`.
- **Static validation**: Catch YAML syntax errors, duplicate shot IDs, invalid aspect ratios, and undefined `@character` references before burning generation credits.
- **Multi-model compilation**: Compile the same storyboard to `flow` (Google Flow / Veo), `sora`, or `kling` using modular Jinja2 adapters.
- **Git-native workflow**: Diff prompt edits, branch visual experiments, and package compiled prompt sheets alongside structured asset archive folders (`S01_v1.mp4`).

## Installation

Requires Python 3.10+.

```bash
# Run directly with uvx (once published to PyPI)
uvx shotcraft --help

# Or install with pip / uv
pip install shotcraft
```

For local development from source:

```bash
git clone https://github.com/timi8963/shotcraft
cd shotcraft
uv pip install -e ".[dev]"
```

## Quickstart

```bash
# 1. Create an annotated starter storyboard.yaml
shotcraft init

# 2. Validate YAML syntax, @character references, and total duration
shotcraft validate storyboard.yaml

# 3. Compile prompts for Google Flow (Veo), Sora, or Kling
shotcraft compile storyboard.yaml -t flow
shotcraft compile storyboard.yaml -t sora --format json
shotcraft compile storyboard.yaml -t kling --copy

# 4. Generate a local project package with prompt sheets & asset archive placeholders
shotcraft pack storyboard.yaml
```

## Storyboard Schema (`storyboard.yaml`)

```yaml
project:
  title: "Midnight Tea House"
  aspect_ratio: "2.39:1"
  fps: 24

global_style:
  lighting: "Warm tungsten lantern glow contrasted with cool cobalt street light"
  color_grade: "35mm Kodak Vision3 film emulation, deep shadows"
  camera_defaults:
    lens: "40mm anamorphic"
    aperture: "f/2.0"
    movement: "Slow dolly-in"

characters:
  kenji: "Kenji, a 60-year-old master tea brewer in a dark indigo linen apron"
  mei: "Mei, a young traveler in a damp charcoal trench coat"

shots:
  - id: "S01"
    duration: 5
    lens: "28mm anamorphic"
    movement: "Smooth exterior crane down"
    visual: "@mei approaches a tiny cedar tea house in the rain."
    audio: "Steady rain on tiled eaves, wooden door sliding open"

  - id: "S02"
    duration: 4
    visual: "@kenji pours steaming sencha into a ceramic cup."
    audio: "Delicate trickle of hot tea, gentle kettle simmer"
```

Per-shot `lens`, `aperture`, `movement`, `lighting`, and `color_grade` automatically inherit from `global_style` unless explicitly overridden.

## CLI Reference

| Command | Description |
| --- | --- |
| `shotcraft init [-o PATH] [--force]` | Generate an annotated `storyboard.yaml` starter template. |
| `shotcraft validate [FILE]` | Validate schema, check `@character` definitions, and summarize duration & shots. |
| `shotcraft compile [FILE] -t <flow\|sora\|kling> [-f markdown\|json] [-s SHOT_ID] [-o PATH] [-c]` | Compile storyboard into target model prompts, optionally writing to a file or copying to clipboard. |
| `shotcraft pack [FILE] [-o DIR] [-t TARGET]` | Build a local production pack containing `prompts/`, `manifest.json`, and `assets/S01/S01_v1.mp4.placeholder`. |

## Project Structure

```text
shotcraft/
├── src/shotcraft/
│   ├── cli.py          # Typer CLI commands
│   ├── schema.py       # Pydantic v2 models & @character validation
│   ├── compiler.py     # Multi-model Jinja2 compiler & Markdown/JSON renderers
│   ├── packager.py     # Local project pack builder
│   ├── templates.py    # Starter storyboard.yaml template
│   └── adapters/       # Model-specific Jinja2 prompt templates (flow, sora, kling)
├── examples/           # Complete sample storyboards
├── tests/              # Pytest unit & CLI test suite
└── pyproject.toml      # PyPI & uvx packaging metadata
```

## Development

```bash
pytest -v
```

## License

MIT License — see [LICENSE](LICENSE).
