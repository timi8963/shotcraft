"""Starter storyboard.yaml template for `shotcraft init`."""

STARTER_STORYBOARD_YAML = """\
# Shotcraft Storyboard — Prompt-as-Code for AI Video
# Run `shotcraft validate` to check schema & @character references.
# Run `shotcraft compile -t flow` (or sora / kling) to build model-ready prompts.

project:
  title: "Neon Rain — Short Film"
  aspect_ratio: "16:9"
  fps: 24

global_style:
  lighting: "Moody neon reflections on wet asphalt, soft rim lighting"
  color_grade: "Teal and amber cyberpunk cinema LUT, rich shadows"
  camera_defaults:
    lens: "35mm anamorphic"
    aperture: "f/2.0"
    movement: "Slow cinematic push-in"

# Reusable character tokens — reference them in shots[].visual with @name
characters:
  aria: "Aria, a 26-year-old East Asian courier in a weathered translucent rain jacket with glowing cyan collar accents and wet shoulder-length black hair"
  drone: "a compact matte-black delivery quadcopter with a pulsing amber optical sensor"

shots:
  - id: "S01"
    duration: 5
    lens: "24mm anamorphic"
    movement: "Low-angle tracking shot gliding across rain puddles"
    visual: "@aria steps out from a steam-filled alley onto a neon-lit Tokyo side street, holding a sealed metallic case while rain streaks across her visor."
    audio: "Steady rain pattering on umbrellas, distant synth hum, muted footsteps on wet pavement"

  - id: "S02"
    duration: 4
    lens: "85mm prime"
    aperture: "f/1.4"
    movement: "Static close-up with subtle handheld breathing"
    visual: "Tight portrait of @aria looking up as neon kanji signs reflect across her eyes and raindrops bead on her collar."
    audio: "Soft breath, faint electrical buzz from overhead signage"

  - id: "S03"
    duration: 6
    movement: "Orbiting medium shot pulling back to reveal the street"
    visual: "@drone descends through the mist and hovers beside @aria, scanning the metallic case with a narrow amber laser beam."
    audio: "High-pitched rotor whir, crisp electronic confirmation chime, thunder rolling in the distance"
"""
