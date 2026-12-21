"""Build a local storyboard, preview or delivery MP4 from one approved story file."""

import argparse
import html
import json
import shutil
import subprocess as sp
import tempfile
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from PIL import Image
from stats import Year, require
from timeline import Film


def ff(*args, **kw):
    return sp.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", *map(str, args)], check=True, **kw
    )


def probe(path):
    raw = sp.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    )
    return json.loads(raw)


class Media:
    def __init__(self, root, scratch):
        self.root, self.tmp = root, scratch
        self.bank = {}

    def resolve(self, item):
        p = (self.root / Path(item["path"]).expanduser()).resolve(strict=True)
        require(p.is_file(), "Expected a local media file")
        return p

    def __call__(self, item, t, wide):
        key = (id(item), wide)
        if key not in self.bank:
            p = self.resolve(item)
            prefix = self.tmp / str(len(self.bank))
            prefix.mkdir()
            w, h = (864, 540) if wide else (540, 540)
            x, y = item.get("x", 0.5), item.get("y", 0.5)
            # Decode only the approved window. The source sound never enters the edit.
            filt = (
                f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,"
                f"crop={w}:{h}:(iw-ow)*{x}:(ih-oh)*{y},setsar=1"
            )
            ff(
                "-ss",
                item.get("start", 0),
                "-i",
                p,
                "-t",
                4.7 if wide else 6.5,
                "-map",
                "0:v:0",
                "-vf",
                filt,
                "-an",
                "-q:v",
                2,
                "-start_number",
                0,
                prefix / "%03d.jpg",
            )
            frames = len(list(prefix.glob("*.jpg")))
            require(frames > 0, f"No frames in the selected window of {p.name}")
            if frames < (139 if wide else 193):
                print(f"Check the hold at the end of {p.name} ({frames / 30:.2f} s available)")
            self.bank[key] = (prefix, frames)
        folder, n = self.bank[key]
        return self.read(folder, min(n - 1, round(t * 30)))

    @staticmethod
    @lru_cache(32)
    def read(folder, i):
        with Image.open(folder / f"{i:03d}.jpg") as im:
            return im.convert("RGB")


def board(film, out):
    canvas = Image.new("RGB", (4 * 324, 405 * ((len(film.samples) + 3) // 4)), "#101514")
    for j, t in enumerate(film.samples):
        canvas.paste(
            film.paint(t).resize((324, 405), Image.Resampling.LANCZOS), (j % 4 * 324, j // 4 * 405)
        )
    canvas.save(out)


def soundtrack(film, tmp):
    item = film.s.doc.get("music")
    if item is None:
        return []
    path = film.frames.resolve(item)
    out = tmp / "sound.wav"
    start = item.get("start", 0)
    dur = film.duration
    fade = item.get("fade", 1.35)
    require(type(fade) in (float, int) and 0.1 <= fade <= 5, "Choose a fade from 0.1 to 5 seconds")
    af = (
        f"atrim=duration={dur},asetpts=PTS-STARTPTS,afade=t=in:d=0.04,"
        f"afade=t=out:st={dur - fade}:d={fade}:curve=qsin,loudnorm=I=-14:TP=-2:LRA=10"
    )
    ff(
        "-ss",
        start,
        "-i",
        path,
        "-vn",
        "-filter:a",
        af,
        "-ac",
        2,
        "-ar",
        48000,
        "-c:a",
        "pcm_f32le",
        out,
    )
    require(
        abs(float(probe(out)["format"]["duration"]) - dur) < 0.035,
        "Choose a long enough music excerpt, or leave music out",
    )
    return ["-i", str(out)]


def encode(film, path, draft, tmp):
    fps = 30 if draft else 60
    w, h = (432, 540) if draft else (1080, 1350)
    n = round(film.duration * fps)
    audio = soundtrack(film, tmp)
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-s",
        f"{w}x{h}",
        "-pixel_format",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "-",
        *audio,
        "-map",
        "0:v",
    ]
    if audio:
        args += ["-map", "1:a", "-c:a", "aac", "-b:a", "256k"]
    args += [
        "-map_metadata",
        "-1",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-crf",
        "19" if draft else "15",
        "-preset",
        "fast",
        "-movflags",
        "+faststart+write_colr",
        str(path),
    ]
    with sp.Popen(args, stdin=sp.PIPE) as proc:
        for i in range(n):
            t = i / fps
            im = film.paint(t)
            if draft:
                im = im.resize((w, h), Image.Resampling.BILINEAR)
            elif any(
                a < t < b
                for a, b in [
                    (2.86, 4.4),
                    (6.65, 7.59),
                    (10.37, 11.43),
                    (21.33, 22.8),
                    (26.8, 27.78),
                    (29.05, 30.15),
                    (film.end, film.end + 0.92),
                    (film.end + 2.72, film.end + 4.13),
                ]
            ):
                blur = Image.blend(film.paint(t - 0.004), film.paint(t + 0.004), 0.5)
                im = Image.blend(blur, im, 0.54)
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        require(proc.wait() == 0, "Video encoding failed")
    info = probe(path)
    v = info["streams"][0]
    require(
        (
            v["width"],
            v["height"],
            int(v["nb_frames"]),
            v["pix_fmt"],
            v.get("color_space"),
            v.get("color_primaries"),
            v.get("color_transfer"),
        )
        == (w, h, n, "yuv420p", "bt709", "bt709", "bt709"),
        "Check export dimensions, frames and colour",
    )
    require(len(info["streams"]) == 1 + bool(audio), "Unexpected stream count")
    for stream in info["streams"]:
        require(abs(float(stream["duration"]) - film.duration) < 0.045, "Check stream timing")
    ff("-i", path, "-f", "null", "-")
    print(f"Checked {w} × {h}, {fps} fps, {n} frames, {film.duration} s")


def review(film, path):
    buttons = "".join(
        f'<button data-time="{t}">{html.escape(label)}</button>'
        for label, t in zip(film.labels, film.samples)
    )
    return f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GitHub Wrapped · {film.s.year}</title><style>
body{{background:#091a16;color:#fff7e7;margin:3vh auto;width:min(94%,960px);font:16px system-ui}}
h1{{font-size:clamp(24px,4vw,42px);letter-spacing:-.05em}}
main{{display:flex;flex-wrap:wrap;gap:22px}}video{{width:min(100%,58vh);aspect-ratio:4/5;max-height:76vh;background:#000}}
nav{{flex:1 1 245px}}button{{background:#21342e;color:inherit;font:inherit;border:0;border-radius:6px;padding:10px;margin:3px;cursor:pointer}}
button:hover,button:focus{{background:#98fd6c;color:#071c18}}</style>
<h1>My year on GitHub · {film.s.year}</h1><main><video playsinline controls src="{quote(path.name)}"></video>
<nav><p>Jump to a moment</p><button data-time="0">Start</button>{buttons}
<p>{film.duration:g} seconds · {"With music" if "music" in film.s.doc else "Silent"}</p></nav></main>
<script>const video=document.querySelector('video')
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{{video.currentTime=Number(b.dataset.time);video.play()}})</script>"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("story", type=Path)
    cli.add_argument("--mode", choices=["check", "board", "preview", "final"], default="check")
    cli.add_argument("--out", type=Path)
    opts = cli.parse_args()
    data = Year(json.loads(opts.story.read_text(encoding="utf8")))
    print(json.dumps(data.summary(), ensure_ascii=False))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        media = Media(opts.story.resolve().parent, tmp)
        film = Film(data, media)
        print(f"{film.duration:g} seconds")
        for clip in [*film.montage, *[p["clip"] for p in data.projects if "clip" in p]]:
            media.resolve(clip)
        if "music" in data.doc:
            media.resolve(data.doc["music"])
        if opts.mode == "check":
            return
        out = opts.out
        still = opts.mode == "board"
        require(
            out and out.suffix.lower() == (".png" if still else ".mp4"),
            "Use --out with .png for board or .mp4 for video",
        )
        page = out.with_suffix(".html")
        require(not out.exists() and (still or not page.exists()), "Use a new filename")
        require(out.parent.is_dir(), "Choose an existing output directory")
        path = tmp / ("sheet.png" if still else "film.mp4")
        if still:
            board(film, path)
        else:
            encode(film, path, opts.mode == "preview", tmp)
        with path.open("rb") as src, out.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        if not still:
            with page.open("x", encoding="utf8") as f:
                f.write(review(film, out))


if __name__ == "__main__":
    main()
