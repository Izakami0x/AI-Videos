#!/usr/bin/env python3
"""Render EP1 still-image shots into one vertical MP4 with optional audio."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHOTLIST_JSON = ROOT / "shotlist.json"
IMAGE_DIR = ROOT / "assets" / "images"
AUDIO_DIR = ROOT / "audio"
OUTPUT_DIR = ROOT / "output"
WORK_DIR = ROOT / "work"


@dataclass
class Shot:
    number: int
    start: float
    end: float
    narration: str
    image_prompt: str
    motion_prompt: str

    @property
    def duration(self) -> float:
        return self.end - self.start


def parse_shotlist(path: Path = SHOTLIST_JSON) -> list[Shot]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing normalized shot data: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    style = data.get("style_block", "").strip()
    shots: list[Shot] = []

    for item in data.get("shots", []):
        try:
            start_text, end_text = item["time"].split("-", 1)
            start, end = float(start_text), float(end_text)
            number = int(item["number"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid shot entry in {path}: {item!r}") from exc

        scene_prompt = item.get("scene_prompt", "").strip()
        full_prompt = f"{style}\n\n{scene_prompt}" if style else scene_prompt
        if end <= start:
            raise ValueError(f"Shot {number} has a non-positive duration")

        shots.append(
            Shot(
                number=number,
                start=start,
                end=end,
                narration=item.get("narration", "").strip(),
                image_prompt=full_prompt,
                motion_prompt=item.get("motion_prompt", "").strip(),
            )
        )

    if not shots:
        raise ValueError("No shots found in shotlist.json")

    shots.sort(key=lambda item: (item.start, item.number))
    previous_end = 0.0
    for shot in shots:
        if shot.start < previous_end - 0.02:
            raise ValueError(
                f"Timeline overlap before shot {shot.number}: starts at {shot.start:.3f}s "
                f"but previous shot ends at {previous_end:.3f}s"
            )
        previous_end = shot.end

    return shots


def require_tools() -> None:
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        raise RuntimeError(
            "Missing required executable(s): "
            + ", ".join(missing)
            + ". Install FFmpeg and add its bin folder to PATH."
        )


def image_path(shot: Shot) -> Path:
    return IMAGE_DIR / f"shot_{shot.number:03d}.png"


def classify_motion(prompt: str) -> str:
    p = prompt.lower()
    if any(word in p for word in ("pull-back", "pull back", "zoom out", "crane pull")):
        return "pull"
    if any(word in p for word in ("whip-pan left", "whip pan left", "pan left", "track left")):
        return "left"
    if any(word in p for word in ("whip-pan right", "whip pan right", "pan right", "track right")):
        return "right"
    if any(word in p for word in ("tilt-up", "tilt up", "rise", "upward tilt")):
        return "up"
    if any(word in p for word in ("tilt-down", "tilt down", "drop", "downward tilt")):
        return "down"
    if any(word in p for word in ("snap-zoom", "snap zoom", "rapid zoom", "quick dolly-in")):
        return "snap"
    return "push"


def render_gap(duration: float, destination: Path, width: int, height: int, fps: int) -> None:
    """Create a black placeholder for a missing timeline interval; never compress time."""
    frames = max(1, round(duration * fps))
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:r={fps}",
            "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", str(destination),
        ],
        check=True,
    )


def render_shot(
    shot: Shot,
    destination: Path,
    width: int,
    height: int,
    fps: int,
    crf: int,
    preset: str,
) -> None:
    source = image_path(shot)
    if not source.is_file():
        raise FileNotFoundError(
            f"Missing image for shot {shot.number}: {source}\n"
            "Generate the still from the IMAGE PROMPT and save it with this exact filename."
        )

    frames = max(1, round(shot.duration * fps))
    motion = classify_motion(shot.motion_prompt)
    zoom = "if(eq(on,0),1.0,min(zoom+0.0009,1.10))"
    if motion == "pull":
        zoom = "if(eq(on,0),1.10,max(zoom-0.0009,1.0))"
    elif motion == "snap":
        zoom = "if(lte(on,3),1.0+on*0.018,1.054)"

    if motion in ("left", "right"):
        x = "(iw-iw/zoom)*on/" + str(frames)
        if motion == "right":
            x = "(iw-iw/zoom)*(1-on/" + str(frames) + ")"
        y = "ih/2-(ih/zoom/2)"
    elif motion in ("up", "down"):
        x = "iw/2-(iw/zoom/2)"
        y = "(ih-ih/zoom)*on/" + str(frames)
        if motion == "down":
            y = "(ih-ih/zoom)*(1-on/" + str(frames) + ")"
    else:
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"

    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='{zoom}':x='{x}':y='{y}':d={frames}:"
        f"s={width}x{height}:fps={fps},format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-loop", "1", "-i", str(source),
            "-vf", vf, "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-r", str(fps), "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(destination),
        ],
        check=True,
    )


def write_concat_file(clips: list[Path], path: Path) -> None:
    lines = []
    for clip in clips:
        escaped = str(clip.resolve()).replace("\\", "/").replace("'", r"'\''")
        lines.append(f"file '{escaped}'")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def mix_audio(
    video_path: Path,
    output_path: Path,
    narration: Path | None,
    music: Path | None,
) -> None:
    inputs = ["-i", str(video_path)]
    filters = []
    labels = []
    index = 1

    if narration and narration.is_file():
        inputs += ["-i", str(narration)]
        filters.append(f"[{index}:a]aresample=48000,volume=1.0[narr]")
        labels.append("[narr]")
        index += 1

    if music and music.is_file():
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        filters.append(f"[{index}:a]aresample=48000,volume=0.18[music]")
        labels.append("[music]")

    if labels:
        filters.append(
            "".join(labels)
            + f"amix=inputs={len(labels)}:duration=longest:dropout_transition=2[aout]"
        )
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *inputs, "-filter_complex", ";".join(filters),
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", str(output_path),
        ]
    else:
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video_path), "-c", "copy", str(output_path),
        ]
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render EP1 into one MP4.")
    parser.add_argument("--check", action="store_true", help="Validate tools, shot data, and still images without rendering.")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument("--preset", default="medium")
    parser.add_argument("--narration", type=Path, default=AUDIO_DIR / "narration.wav")
    parser.add_argument("--music", type=Path, default=AUDIO_DIR / "music.wav")
    args = parser.parse_args()

    try:
        require_tools()
        shots = parse_shotlist()
        missing_images = [shot.number for shot in shots if not image_path(shot).is_file()]
        total_duration = max(shot.end for shot in shots)
        gaps = []
        cursor = 0.0
        for shot in shots:
            if shot.start > cursor + 0.02:
                gaps.append((cursor, shot.start, shot.start - cursor))
            cursor = max(cursor, shot.end)

        print(f"Shots in source: {len(shots)}")
        print(f"Timeline end: {total_duration:.2f}s ({total_duration / 60:.2f} min)")
        print(f"Timeline gaps: {len(gaps)} (rendered as black placeholders to preserve timing)")
        if gaps:
            print("Gap intervals: " + ", ".join(f"{a:.1f}-{b:.1f}s" for a, b, _ in gaps))
        if missing_images:
            print(f"Missing still images: {len(missing_images)}")
            print("First missing shot numbers: " + ", ".join(map(str, missing_images[:25])))
        if args.check:
            if missing_images:
                print("Validation incomplete: add the missing shot images before rendering.")
                return 2
            print("Validation passed.")
            return 0

        if missing_images:
            raise RuntimeError(
                f"{len(missing_images)} shot image(s) are missing. Run with --check for the list."
            )

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        clips: list[Path] = []
        cursor = 0.0

        for index, shot in enumerate(shots, 1):
            if shot.start > cursor + 0.02:
                gap_duration = shot.start - cursor
                gap_clip = WORK_DIR / f"gap_{cursor:09.3f}_{shot.start:09.3f}.mp4"
                print(f"[gap] {cursor:.2f}-{shot.start:.2f}s (black placeholder)")
                render_gap(gap_duration, gap_clip, args.width, args.height, args.fps)
                clips.append(gap_clip)

            clip = WORK_DIR / f"shot_{shot.number:03d}.mp4"
            print(f"[{index}/{len(shots)}] Rendering shot {shot.number} ({shot.duration:.2f}s)")
            render_shot(shot, clip, args.width, args.height, args.fps, args.crf, args.preset)
            clips.append(clip)
            cursor = shot.end

        concat_file = WORK_DIR / "concat.txt"
        silent_video = WORK_DIR / "EP1_silent.mp4"
        write_concat_file(clips, concat_file)
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "concat", "-safe", "0", "-i", str(concat_file),
                "-c", "copy", "-movflags", "+faststart", str(silent_video),
            ],
            check=True,
        )

        final_video = OUTPUT_DIR / "EP1.mp4"
        narration = args.narration if args.narration.is_file() else None
        music = args.music if args.music.is_file() else None
        mix_audio(silent_video, final_video, narration, music)
        print(f"\nFinished: {final_video}")
        return 0
    except (FileNotFoundError, RuntimeError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
