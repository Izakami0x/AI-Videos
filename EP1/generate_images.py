#!/usr/bin/env python3
"""Generate EP1 stills through a locally running ComfyUI server."""

from __future__ import annotations

import argparse
import json
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHOTLIST = ROOT / "shotlist.json"
WORKFLOW = ROOT / "comfyui_workflow_api.json"
IMAGE_DIR = ROOT / "assets" / "images"
DEFAULT_NEGATIVE = (
    "text, typography, lettering, words, captions, subtitles, speech bubbles, "
    "watermarks, signatures, logos, UI, interface overlays, page numbers, "
    "flat anime coloring, generic cel shading, cartoon, chibi, exaggerated eyes, "
    "thick outlines, plastic skin, oversaturated colors, neon grading, excessive "
    "bloom, low detail, unfinished sketch, malformed anatomy, extra fingers, "
    "missing fingers, duplicated limbs, distorted perspective, clutter"
)


def request_json(url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"} if data else {}
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def extract_prompts(data: dict, shot: dict) -> tuple[str, str]:
    style = data.get("style_block", "").strip()
    negative = DEFAULT_NEGATIVE
    marker = "## 15. NEGATIVE PROMPTS"
    if marker in style:
        before, after = style.split(marker, 1)
        negative_section = after.split("## 16.", 1)[0]
        negative = negative_section.split("\n", 1)[-1].strip() or DEFAULT_NEGATIVE
        style = before + "\n\n" + ("## 16." + after.split("## 16.", 1)[1] if "## 16." in after else "")
    positive = "\n\n".join(part for part in (style, shot.get("scene_prompt", "").strip()) if part)
    return positive, negative


def wait_for_image(base_url: str, prompt_id: str, timeout: int) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        history = request_json(f"{base_url}/history/{prompt_id}")
        entry = history.get(prompt_id)
        if entry and entry.get("outputs"):
            for node in entry["outputs"].values():
                images = node.get("images", [])
                if images:
                    return images[0]
        time.sleep(2)
    raise TimeoutError(f"ComfyUI did not finish prompt {prompt_id} within {timeout}s")


def download_image(base_url: str, image: dict, destination: Path) -> None:
    query = urllib.parse.urlencode({
        "filename": image["filename"],
        "subfolder": image.get("subfolder", ""),
        "type": image.get("type", "output"),
    })
    with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=120) as response:
        destination.write_bytes(response.read())


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate missing EP1 images with ComfyUI.")
    parser.add_argument("--url", default="http://127.0.0.1:8188", help="ComfyUI server URL")
    parser.add_argument("--checkpoint", default="sd_xl_base_1.0.safetensors")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--limit", type=int, default=0, help="Generate at most N shots (0 = all missing)")
    parser.add_argument("--force", action="store_true", help="Regenerate images that already exist")
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--height", type=int, default=1792)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--cfg", type=float, default=6.5)
    args = parser.parse_args()

    try:
        data = json.loads(SHOTLIST.read_text(encoding="utf-8"))
        workflow_template = json.loads(WORKFLOW.read_text(encoding="utf-8"))
        base = args.url.rstrip("/")
        request_json(f"{base}/system_stats")
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        shots = sorted(data["shots"], key=lambda s: int(s["number"]))
        pending = [
            s for s in shots
            if args.force or not (IMAGE_DIR / f"shot_{int(s['number']):03d}.png").exists()
        ]
        if args.limit:
            pending = pending[:args.limit]
        print(f"Shots in source: {len(shots)} | queued for generation: {len(pending)}")
        if not pending:
            print("All shot images already exist. Nothing to do.")
            return 0

        for index, shot in enumerate(pending, 1):
            number = int(shot["number"])
            positive, negative = extract_prompts(data, shot)
            workflow = json.loads(json.dumps(workflow_template))
            workflow["1"]["inputs"]["ckpt_name"] = args.checkpoint
            workflow["2"]["inputs"]["text"] = positive
            workflow["3"]["inputs"]["text"] = negative
            workflow["4"]["inputs"]["width"] = args.width
            workflow["4"]["inputs"]["height"] = args.height
            workflow["5"]["inputs"]["steps"] = args.steps
            workflow["5"]["inputs"]["cfg"] = args.cfg
            workflow["5"]["inputs"]["seed"] = 20261211 + number
            workflow["7"]["inputs"]["filename_prefix"] = f"EP1/shot_{number:03d}"
            queued = request_json(f"{base}/prompt", {"prompt": workflow})
            prompt_id = queued.get("prompt_id")
            if not prompt_id:
                raise RuntimeError(f"ComfyUI rejected shot {number}: {queued}")
            image = wait_for_image(base, prompt_id, args.timeout)
            destination = IMAGE_DIR / f"shot_{number:03d}.png"
            download_image(base, image, destination)
            print(f"[{index}/{len(pending)}] Shot {number}: saved {destination.name}")

        print("Image generation queue completed.")
        return 0
    except (OSError, ValueError, KeyError, urllib.error.URLError, TimeoutError, RuntimeError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
