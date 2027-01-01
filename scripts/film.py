"""Put the recorded frames together with the captions: an MP4 film and a short animated preview for the README.

    python scripts/film.py join media-out/film media-out/raw.mp4     frames to one film without captions
    python scripts/film.py finish media-out/raw.mp4 media-out/film/film.json docs/media     captions and preview

It needs ffmpeg.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def ffmpeg(*arguments: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *arguments], check=True)


def join(folder: Path, target: Path) -> None:
    """Each frame stays until the next one came. That gives back the real speed."""
    film = json.loads((folder / "film.json").read_text("utf-8"))
    frames = film["frames"]
    lines = []
    for number, frame in enumerate(frames):
        until = frames[number + 1]["at"] if number + 1 < len(frames) else film["end"]
        lines += [f"file '{(folder / frame['file']).resolve().as_posix()}'", f"duration {max(0.001, until - frame['at']):.3f}"]
    lines.append(f"file '{(folder / frames[-1]['file']).resolve().as_posix()}'")
    with tempfile.TemporaryDirectory() as place:
        listing = Path(place) / "frames.txt"
        listing.write_text("\n".join(lines) + "\n", "utf-8")
        ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-vf", "fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(target))


def finish(raw: Path, notes: Path, target: Path) -> None:
    film = json.loads(notes.read_text("utf-8"))
    offset = film["frames"][0]["at"]
    captions = film["captions"]
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as place:
        steps = ["pad=iw:ih+72:0:0:color=0x14120f"]
        for number, caption in enumerate(captions):
            start = max(0, caption["at"] - offset)
            end = captions[number + 1]["at"] - offset if number + 1 < len(captions) else film["end"]
            words = Path(place) / f"{number}.txt"
            words.write_text(caption["text"], "utf-8")
            steps.append(f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:textfile={words.as_posix()}:fontsize=24:fontcolor=0xf3efe8:x=(w-text_w)/2:y=h-48:enable='between(t,{start:.2f},{end - 0.02:.2f})'")
        ffmpeg("-i", str(raw), "-vf", ",".join(steps), "-c:v", "libx264", "-crf", "23", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(target / "spec-desk.mp4"))
    preview(target / "spec-desk.mp4", target / "preview.gif")


def preview(film: Path, target: Path) -> None:
    """A few moments of the film, a bit faster, for the top of the README. The times fit the film of this version."""
    moments = [(3.4, 5.8), (6.8, 13.6), (26.0, 37.8), (47.8, 51.0), (70.6, 75.6)]
    chosen = "+".join(f"between(t,{start},{end})" for start, end in moments)
    look = f"select='{chosen}',setpts=N/30/TB,setpts=PTS/1.5,fps=10,scale=960:-1:flags=lanczos"
    ffmpeg("-i", str(film), "-vf", f"{look},split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(target))


if __name__ == "__main__":
    job, *paths = sys.argv[1:]
    {"join": join, "finish": finish}[job](*(Path(p) for p in paths))
