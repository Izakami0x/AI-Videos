# EP1 — Video Rendering Project

This folder contains the local rendering pipeline for Episode 1.

## What this project does

- Reads the shot table from `shotlist.md`.
- Matches each shot to a still image in `assets/images/`.
- Applies a restrained camera-motion effect based on the shot's motion prompt.
- Renders the shots in timeline order and joins them into one MP4.
- Optionally mixes a narration track and background music into the final video.

**Important:** the image prompts describe the artwork, but ordinary Python/FFmpeg code does not create those painterly images by itself. The corresponding still images must first be generated with an image-generation tool and saved using the filenames below. This project automates motion treatment, sequencing, audio mixing, and final rendering; it does not pretend that a still-image renderer can reproduce every complex action in a motion prompt.

## Folder layout

```
EP1/
  assets/
    images/                 # shot_001.png, shot_002.png, ...
  audio/
    narration.wav           # optional full narration track
    music.wav               # optional background music
  output/
  shotlist.md               # copy the supplied shotlist.md here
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

1. Copy the supplied `shotlist.md` into this `EP1` folder.
2. Create `EP1/assets/images/`.
3. Generate one image per shot using the IMAGE PROMPT column. Save each image as `shot_NNN.png`, using a three-digit shot number (for example, `shot_001.png`).
4. Optionally place a continuous narration track at `audio/narration.wav` and background music at `audio/music.wav`.
5. Open a terminal in this folder and run:

```powershell
python render.py --check
python render.py
```

The final file is written to `output/EP1.mp4`.

## Export settings

Defaults: 1080 × 1920 (vertical 9:16), 30 FPS, H.264 video, AAC audio.

Change settings with command-line options, for example:

```powershell
python render.py --width 1080 --height 1920 --fps 30 --crf 18
```

## Prompt export

To export the per-shot image and motion prompts into a CSV for an image-generation workflow:

```powershell
python prepare_prompts.py
```

This creates `output/EP1_prompts.csv`. It is a production aid; the final deliverable remains one combined MP4.

## Motion implementation note

The renderer maps common camera instructions (push-in, pull-back, pan, tilt, and zoom) to simple 2D camera moves on each still image. It cannot create new body animation, lip-sync, or physically accurate scene changes from a single still. For those shots, use a generated video clip or multiple image layers/frames as the source asset; the renderer can still sequence and mix those assets in a later pipeline revision.
