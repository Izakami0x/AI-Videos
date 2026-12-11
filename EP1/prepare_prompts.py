#!/usr/bin/env python3
"""Export EP1 image and motion prompts to CSV."""

import csv
from render import parse_shotlist, OUTPUT_DIR, SHOTLIST_JSON


def main() -> None:
    shots = parse_shotlist(SHOTLIST_JSON)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUTPUT_DIR / "EP1_prompts.csv"
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "shot_number", "start_seconds", "end_seconds", "duration_seconds",
            "narration", "image_prompt", "motion_prompt", "required_image_filename"
        ])
        for shot in shots:
            writer.writerow([
                shot.number, shot.start, shot.end, shot.duration, shot.narration,
                shot.image_prompt, shot.motion_prompt,
                f"shot_{shot.number:03d}.png"
            ])
    print(f"Exported {len(shots)} shots to {target}")


if __name__ == "__main__":
    main()
