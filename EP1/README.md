# EP1 — Video Rendering Project

This folder contains the complete local still-generation and video-rendering workflow for Episode 1.

## Included source material

- `shotlist.json`: all 439 shot rows found in the supplied shot list.
- The source numbering runs through shot 449, but ten shot numbers are absent: **5, 41, 89, 93, 137, 187, 262, 349, 370, and 430**.
- The supplied timeline ends at **13:05.9**. The renderer preserves timeline gaps with black placeholders instead of shifting later shots earlier.

## What the pipeline produces

1. **Still images:** `generate_images.py` sends each shot's full style + scene prompt to a local ComfyUI server and saves `assets/images/shot_NNN.png`.
2. **Final video:** `render.py` turns the stills into timed clips with restrained camera movement, then combines them into `output/EP1.mp4`.
3. **Audio:** optional continuous narration and music are mixed into the final MP4.
4. **Prompt sheet:** `prepare_prompts.py` exports the complete shot prompt data to CSV.

The still-image stage does not invent complex character animation. Camera motion is applied in the video stage; walking, fighting, speaking, and other body actions require generated video/animation assets rather than one still image.

## Requirements

- Windows 10 or later
- Python 3.10+
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) running locally
- An installed SDXL checkpoint (default: `sd_xl_base_1.0.safetensors`)
- FFmpeg and FFprobe available on PATH for video rendering

No Python packages are required.

## Run the pipeline

### 1. Start ComfyUI

Install ComfyUI, place an SDXL checkpoint in `ComfyUI/models/checkpoints/`, and start its server. The default address is `http://127.0.0.1:8188`.

### 2. Generate all still images

From this `EP1` folder:

```powershell
python generate_images.py
```

The generator skips images that already exist. To generate a small test batch first:

```powershell
python generate_images.py --limit 3
```

To use a different installed checkpoint:

```powershell
python generate_images.py --checkpoint "your-model-name.safetensors"
```

To regenerate all images:

```powershell
python generate_images.py --force
```

Generation is sequential and can take substantial time because there are 439 supplied shots. The script downloads completed images directly into the expected filenames.

### 3. Add audio

Place the full narration at `audio/narration.wav` and optional background music at `audio/music.wav`. Music is mixed at a lower default level than narration.

### 4. Render the episode

```powershell
python render.py --check
python render.py
```

Final output: `output/EP1.mp4`.

### 5. Export the prompt sheet

```powershell
python prepare_prompts.py
```

Output: `output/EP1_prompts.csv`.

## Render settings

Defaults: 1080 × 1920 (vertical 9:16), 30 FPS, H.264, CRF 18. The still-generation default is 1024 × 1792.

```powershell
python render.py --width 1080 --height 1920 --fps 30 --crf 18
```

## Notes and limitations

- Ten source shot numbers are missing; no prompts have been invented for them. Their time intervals remain black placeholders until source material is supplied.
- Image generation is performed by your local ComfyUI installation and uses your PC's available hardware. The repository contains the workflow and automation, not the SDXL model weights.
- The first three images can be generated with `--limit 3` to check composition and model compatibility before committing to the full queue.
- The image generator uses a fixed per-shot seed for reproducibility. Change the seed logic in `generate_images.py` if you want new variations.
- Character identity consistency across hundreds of images is not guaranteed by a basic text-to-image checkpoint alone. A character LoRA or reference-image workflow can improve consistency later.
