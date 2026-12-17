#!/usr/bin/env python3
"""Run a command and render its real transcript as a PNG proof card (work with no user interface).

    proof_card.py --ref PROJ-1 --title "Short title" --out card.png -- make test

The card shows the banner, `$ command`, the last --lines lines of its combined stdout/stderr,
and a footer `exit N · duration` (green on 0, red otherwise). The script runs the command itself,
so the image is the transcript of a command that actually ran; its exit code is the command's.
"""

import argparse
import os
import re
import shlex
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True  # no __pycache__ left in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _font  # noqa: E402

BG = (13, 17, 23)
PROMPT = (125, 211, 252)
OUTPUT = (229, 231, 235)
MUTED = (148, 163, 184)
OK = (74, 222, 128)
KO = (248, 113, 113)
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
FONT_SIZE = 16
LINE_HEIGHT = 22
PAD = 20


def run(argv, timeout):
    """Run `argv`; return (exit code, combined output text, duration in seconds)."""
    start = time.monotonic()
    try:
        # Own process group, so a timeout also stops what the command started in the background.
        process = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            raw, _ = process.communicate(timeout=timeout)
            code = process.returncode
            if code < 0:  # killed by a signal: report it the way a shell does
                code = 128 - code
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raw, _ = process.communicate()
            code, raw = 124, (raw or b"") + f"\n[timed out after {timeout:g} s]".encode()
    except FileNotFoundError:
        code, raw = 127, f"{argv[0]}: command not found".encode()
    except PermissionError:
        code, raw = 126, f"{argv[0]}: permission denied".encode()
    text = ANSI.sub("", raw.decode("utf-8", errors="replace")).replace("\r\n", "\n")
    return code, text, time.monotonic() - start


def tail(text, keep):
    """The last `keep` lines of `text`, and how many lines were dropped above them."""
    lines = text.rstrip("\n").split("\n") if text.strip() else []
    lines = [line.expandtabs(4).rstrip() for line in lines]
    dropped = max(0, len(lines) - keep)
    return lines[dropped:], dropped


def _draw_line(draw, xy, text, fill, mono, fallback):
    """Draw `text`, switching to the proportional font for characters the mono font lacks."""
    x, y = xy
    segment, segment_mono = "", True
    for char in text + "\0":
        char_mono = char == "\0" or _font.covers(char, "mono") or not _font.covers(char)
        if char == "\0" or char_mono != segment_mono:
            if segment:
                font = mono if segment_mono else fallback
                draw.text((x, y), segment, font=font, fill=fill)
                x += font.getlength(segment)
            segment, segment_mono = "", char_mono
        if char != "\0":
            segment += char


def render(argv, code, output, seconds, ref, title, lines, width):
    """The proof card image."""
    Image, ImageDraw, _ = _font.require_pillow()
    mono = _font.load(FONT_SIZE, "mono")
    fallback = _font.load(FONT_SIZE)
    usable = width - 2 * PAD
    shown, dropped = tail(output, lines)
    _font.warn_missing(output)

    rows = []
    for line in _font.wrap("$ " + shlex.join(argv), mono, usable):
        rows.append((line, PROMPT))
    if dropped:
        rows.append((f"… {dropped} lines above", MUTED))
    for line in shown:
        for part in _font.wrap(line, mono, usable) if line else [""]:
            rows.append((part, OUTPUT))
    if not shown:
        rows.append(("(no output)", MUTED))

    banner = _font.render_banner(width, ref, title)
    footer_height = LINE_HEIGHT + 2 * PAD
    height = banner.height + PAD + LINE_HEIGHT * len(rows) + footer_height
    image = Image.new("RGB", (width, height), BG)
    image.paste(banner, (0, 0))
    draw = ImageDraw.Draw(image)
    y = banner.height + PAD
    for text, colour in rows:
        _draw_line(draw, (PAD, y), text, colour, mono, fallback)
        y += LINE_HEIGHT
    draw.line([(PAD, y + PAD // 2), (width - PAD, y + PAD // 2)], fill=MUTED, width=1)
    status = f"exit {code} · {seconds:.1f} s"
    draw.text((PAD, y + PAD), status, font=_font.load(FONT_SIZE, "bold"), fill=OK if code == 0 else KO)
    return image


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        _font.die("put the command after --, e.g. proof_card.py --out card.png -- make test")
    split = argv.index("--")
    options, command = argv[:split], argv[split + 1:]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="the PNG to write")
    parser.add_argument("--ref", default="", help="ticket reference shown in the banner")
    parser.add_argument("--title", default="", help="short title shown in the banner")
    parser.add_argument("--lines", type=int, default=60, help="output lines kept (the last ones, default 60)")
    parser.add_argument("--timeout", type=float, default=300, help="seconds before the command is stopped (default 300)")
    parser.add_argument("--width", type=int, default=1100, help="card width in px (default 1100)")
    args = parser.parse_args(options)
    if not command:
        _font.die("no command after --")
    if args.lines < 1 or args.width < 320 or args.timeout <= 0:
        _font.die("--lines ≥ 1, --width ≥ 320 and --timeout > 0")
    _font.require_pillow()
    _font.require_out_dir(args.out)

    code, output, seconds = run(command, args.timeout)
    sys.stdout.write(output if output.endswith("\n") or not output else output + "\n")
    render(command, code, output, seconds, args.ref, args.title, args.lines, args.width).save(args.out)
    print(f"{args.out}: exit {code} in {seconds:.1f} s", file=sys.stderr)
    sys.exit(code)


if __name__ == "__main__":
    main()
