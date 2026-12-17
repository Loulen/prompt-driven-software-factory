#!/usr/bin/env python3
"""Turn a screen recording (playwright-cli video-start/stop) into a looping GIF with a banner.

    walkthrough.py --video journey.webm --ref PROJ-1 --title "Short title" --out walk.gif

The waits are shortened (ffmpeg mpdecimate: a still stretch keeps a short pause, not its full
length), the GIF is resampled to --fps and --width, a banner "ref · title" is drawn on top with
the embedded font (Pillow, never ffmpeg drawtext), the last frame is held, and it loops forever.
Prints the probed facts of the result; exits non-zero with a message when anything fails.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # no __pycache__ left in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _font  # noqa: E402

BANNER_HEIGHT = 48
SIZE_WARNING = 8 * 1024 * 1024


def _require(tool):
    if not shutil.which(tool):
        _font.die(f"{tool} not found: install ffmpeg (it provides ffmpeg and ffprobe)")


def probe(path, count_frames=False):
    """ffprobe facts of `path`: width, height, duration (s, or None), frames (if counted)."""
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0"]
    if count_frames:
        cmd.append("-count_frames")
    cmd += [
        "-show_entries",
        "stream=width,height,nb_read_frames:format=duration",
        "-of",
        "json",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffprobe failed")
    data = json.loads(result.stdout or "{}")
    streams = data.get("streams") or []
    if not streams:
        raise RuntimeError("no video stream")
    stream = streams[0]
    duration = (data.get("format") or {}).get("duration")
    frames = stream.get("nb_read_frames")
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "duration": float(duration) if duration not in (None, "N/A") else None,
        "frames": int(frames) if frames not in (None, "N/A") else None,
    }


def filter_graph(width, fps, hold, keep_waits, max_seconds):
    """The ffmpeg filter graph: [0] video, [1] banner PNG -> [out] palettised GIF frames."""
    steps = [f"fps={fps}"]
    if not keep_waits:
        # A still stretch keeps one frame out of `fps // 2 + 1`: the pause shrinks, it stays visible.
        steps += [f"mpdecimate=max={max(1, fps // 2)}", f"setpts=N/{fps}/TB"]
    steps += [
        f"trim=duration={max_seconds}",  # cap before the hold, so the last frame still stays
        f"scale={width}:-2:flags=lanczos",
        f"tpad=stop_mode=clone:stop_duration={hold}",
        f"pad=iw:ih+{BANNER_HEIGHT}:0:{BANNER_HEIGHT}",
    ]
    return (
        f"[0:v]{','.join(steps)}[v];[v][1:v]overlay=0:0,split[a][b];"
        "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5[out]"
    )


def encode(video, out, ref, title, width, fps, max_seconds, hold, keep_waits):
    """Write the GIF `out` from `video`; return its probed facts."""
    with tempfile.TemporaryDirectory() as tmp:
        banner = os.path.join(tmp, "banner.png")
        _font.render_banner(width, ref, title, BANNER_HEIGHT).save(banner)
        partial = os.path.join(tmp, "walk.gif")
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-i", video,
            "-i", banner,
            "-filter_complex", filter_graph(width, fps, hold, keep_waits, max_seconds),
            "-map", "[out]",
            "-loop", "0",
            partial,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        produced = os.path.exists(partial) and os.path.getsize(partial) > 0
        if result.returncode != 0 or not produced:
            raise RuntimeError(result.stderr.strip() or "ffmpeg produced no GIF")
        shutil.move(partial, out)
    facts = probe(out, count_frames=True)
    facts["bytes"] = os.path.getsize(out)
    return facts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", required=True, help="the recording (webm from playwright-cli video-stop)")
    parser.add_argument("--out", required=True, help="the GIF to write")
    parser.add_argument("--ref", default="", help="ticket reference shown in the banner")
    parser.add_argument("--title", default="", help="short title shown in the banner")
    parser.add_argument("--width", type=int, default=960, help="GIF width in px (default 960)")
    parser.add_argument("--fps", type=int, default=10, help="GIF frame rate (default 10)")
    parser.add_argument("--max-seconds", type=float, default=40, help="cap on the GIF length (default 40)")
    parser.add_argument("--hold", type=float, default=1.5, help="seconds the last frame stays (default 1.5)")
    parser.add_argument("--keep-waits", action="store_true", help="keep still stretches at full length")
    args = parser.parse_args(argv)

    if not args.ref and not args.title:
        _font.die("give --ref and/or --title: the banner names the ticket")
    if args.width < 64 or args.fps < 1 or args.max_seconds <= 0 or args.hold < 0:
        _font.die("--width ≥ 64, --fps ≥ 1, --max-seconds > 0 and --hold ≥ 0")
    _font.require_out_dir(args.out)
    _require("ffmpeg")
    _require("ffprobe")
    if not os.path.isfile(args.video):
        _font.die(f"video not found: {args.video} (did playwright-cli video-stop run?)")
    if os.path.getsize(args.video) == 0:
        _font.die(f"video is empty: {args.video} (recording failed; record it again)")
    try:
        source = probe(args.video)
    except (RuntimeError, ValueError, KeyError) as e:
        _font.die(f"cannot read the video {args.video}: {e}")
    try:
        facts = encode(
            args.video, args.out, args.ref, args.title, args.width - args.width % 2,
            args.fps, args.max_seconds, args.hold, args.keep_waits,
        )
    except (RuntimeError, ValueError, KeyError) as e:
        _font.die(f"ffmpeg failed on {args.video}: {e}")

    seconds = facts["duration"]
    source_seconds = source["duration"]
    print(
        f"{args.out}: {facts['width']}×{facts['height']}, {facts['frames']} frames, "
        f"{seconds if seconds is not None else '?'} s "
        f"(source {source['width']}×{source['height']}, "
        f"{source_seconds if source_seconds is not None else '?'} s), {facts['bytes']} bytes"
    )
    if seconds is not None and seconds >= args.max_seconds + args.hold - 0.2:
        print(
            f"warning: the journey was cut at --max-seconds {args.max_seconds:g}: the GIF ends"
            " before the journey does. Raise --max-seconds or record a shorter journey.",
            file=sys.stderr,
        )
    if facts["bytes"] > SIZE_WARNING:
        print(
            f"warning: {args.out} is over 8 MB; re-run with a lower --width or --fps, "
            "or a smaller --max-seconds",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
