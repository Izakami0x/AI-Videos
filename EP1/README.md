# EP1 — Video Rendering Project

This folder contains the local rendering pipeline and normalized shot data for Episode 1.

## Included source material

- `shotlist.json`: all 439 shot rows found in the supplied shot list, with the shared visual style block stored once to avoid duplicating it in every prompt.
- The source numbering runs through shot 449, but ten shot numbers are absent: **5, 41, 89, 93, 137, 187, 262, 349, 370, and 430**.
- Those omissions also create ten timeline gaps. The renderer preserves the supplied timestamps by inserting black placeholder segments at those gaps rather than silently shortening the episode. Replace those placeholders when the missing shot descriptions are supplied.

## What this project does

- Reads the shot timings, narration text, image prompts, and motion prompts from `shotlist.json`.
- Matches each shot to a still image in `assets/images/`.
- Applies a restrained 2D camera move based on the motion prompt.
- Preserves timeline gaps with black placeholders.
- Joins all shots into one MP4 and optionally mixes narration and background music.

**Important:** Python/FFmpeg does not generate the painterly artwork from image prompts. The corresponding still images must first be generated with an image-generation tool and saved using the filenames below. The current renderer creates camera movement on still images; it does not synthesize new body animation, lip-sync, or complex scene action from a single image.

## Folder layout

```
EP1/
  assets/images/           # shot_001.png, shot_002.png, ...
  audio/
    narration.wav          # optional full narration track
    music.wav              # optional background music
  output/
  shotlist.json
  render.py
  prepare_prompts.py
  requirements.txt
```

## Requirements

- Windows 10 or later
- Python 3.10+
- FFmpeg and FFprobe installed and available on PATH

No Python packages are required.

## Setup

1. Generate one still image for each available shot using its `image_prompt` in `shotlist.json`.
2. Save each image as `assets/images/shot_NNN.png` using the three-digit shot number (for example, `shot_001.png`).
3. Optionally place a continuous narration track at `audio/narration.wav` and background music at `audio/music.wav`.
4. Open PowerShell in this folder and run:

```powershell
python render.py --check
python render.py
```

The final file is written to `output/EP1.mp4`.

## Prompt export

To export all shot prompts to CSV:

```powershell
python prepare_prompts.py
```

This creates `output/EP1_prompts.csv`.

## Export settings

Defaults: 1080 × 1920 (vertical 9:16), 30 FPS, H.264 video, AAC audio.

```powershell
python render.py --width 1080 --height 1920 --fps 30 --crf 18
```

## Current limitation

The motion prompt is used to select a simple push, pull, pan, tilt, or snap-zoom treatment. If a shot requires a character to walk, punch, turn, speak, or perform another complex action, a still image plus a camera move will not reproduce that action. Those shots need animated/video source assets or a later multi-layer animation workflow.
