"""Make a private visual index of recordings within a supplied media folder."""

import argparse
import json
import subprocess as sp
from io import BytesIO
from pathlib import Path

from make import probe
from PIL import Image, ImageDraw, ImageOps
from stats import require


def scan(folder, output):
    source = folder.resolve(strict=True)
    require(source.is_dir(), "Supply one media folder")
    names = []
    for path in sorted(source.rglob("*")):
        if path.suffix.lower() not in {".mov", ".mp4", ".m4v", ".webm", ".mkv"}:
            continue
        if any(p.startswith(".") for p in path.relative_to(source).parts):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(source) or not path.is_file():
            continue
        names.append(path)
    require(names, "No local recordings found in this folder")
    output.mkdir(exist_ok=False)
    index = []
    for j, path in enumerate(names):
        row = j % 6
        if row == 0:
            page = Image.new("RGB", (1080, 6 * 163), "#0a1714")
            draw = ImageDraw.Draw(page)
        entry = {"id": j + 1, "file": path.relative_to(source).as_posix(), "samples": []}
        index.append(entry)
        try:
            duration = float(probe(path)["format"]["duration"])
            entry["seconds"] = duration
            for i, fraction in enumerate([0.12, 0.38, 0.62, 0.86]):
                stamp = duration * fraction
                r = sp.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-ss",
                        str(stamp),
                        "-i",
                        str(path),
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale=256:140:force_original_aspect_ratio=decrease",
                        "-c:v",
                        "png",
                        "-f",
                        "image2pipe",
                        "-",
                    ],
                    stdout=sp.PIPE,
                    check=True,
                )
                if not r.stdout:
                    continue
                with Image.open(BytesIO(r.stdout)) as thumb:
                    page.paste(
                        ImageOps.pad(thumb.convert("RGB"), (256, 140)), (i * 270 + 7, row * 163)
                    )
                entry["samples"].append(round(stamp, 3))
                draw.text(
                    (i * 270 + 7, row * 163 + 141), f"{j + 1:03}    {stamp:.2f} s", fill="#cdffb3"
                )
        except (sp.CalledProcessError, KeyError, ValueError, OSError):
            entry["inspect_manually"] = True
        if row == 5 or j == len(names) - 1:
            page.crop((0, 0, 1080, (row + 1) * 163)).save(
                output / f"{j // 6 + 1:03}.jpg", quality=93
            )
    (output / "index.json").write_text(json.dumps(index, indent=2), encoding="utf8")
    print(
        f"Indexed {len(index)} local recordings. Check the full interval before selecting a take."
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--out", required=True, type=Path)
    a = cli.parse_args()
    scan(a.directory, a.out)
