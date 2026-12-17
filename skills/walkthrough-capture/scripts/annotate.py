#!/usr/bin/env python3
"""Annotate a screenshot: numbered boxes, optional arrows, a caption strip, an optional banner.

    annotate.py shot.png --spec spec.json --out shot-annotated.png [--ref PROJ-1 --title "Title"]

spec.json is a list (or {"annotations": [...]}) of entries:
    {"box": [x, y, w, h], "label": "What to look at", "arrow_from": [x, y]}
`box` is in the screenshot's pixels; `arrow_from` is optional. Each box gets a numbered badge,
and the caption strip under the image lists "n. label". Text uses the embedded DejaVu font.
"""

import argparse
import json
import math
import os
import sys

sys.dont_write_bytecode = True  # no __pycache__ left in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _font  # noqa: E402

FRAME = (225, 29, 72)
BADGE_TEXT = (255, 255, 255)
CAPTION_BG = (249, 250, 251)
CAPTION_TEXT = (17, 24, 39)
LINE = 3


def _numbers(value, count):
    return (
        isinstance(value, list)
        and len(value) == count
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
    )


def parse_spec(raw, size):
    """Validated annotations from the decoded JSON `raw`, for an image of `size` (w, h)."""
    entries = raw.get("annotations") if isinstance(raw, dict) else raw
    if not isinstance(entries, list) or not entries:
        raise ValueError("the spec must be a non-empty list of annotations")
    width, height = size
    annotations = []
    for n, entry in enumerate(entries, 1):
        where = f"annotation {n}"
        if not isinstance(entry, dict):
            raise ValueError(f"{where}: expected an object with box and label")
        label = entry.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"{where}: missing label")
        box = entry.get("box")
        if not _numbers(box, 4):
            raise ValueError(f"{where} ({label}): box must be [x, y, w, h]")
        x, y, w, h = box
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
            raise ValueError(
                f"{where} ({label}): box {box} is outside the {width}×{height} image"
            )
        arrow = entry.get("arrow_from")
        if arrow is not None and not _numbers(arrow, 2):
            raise ValueError(f"{where} ({label}): arrow_from must be [x, y]")
        annotations.append({"box": [int(v) for v in box], "label": label.strip(), "arrow": arrow})
    return annotations


def _nearest_point(box, point):
    x, y, w, h = box
    px, py = point
    return (min(max(px, x), x + w), min(max(py, y), y + h))


def _arrow(draw, start, end):
    draw.line([start, end], fill=FRAME, width=LINE + 1)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head = 16
    left = (end[0] - head * math.cos(angle - 0.45), end[1] - head * math.sin(angle - 0.45))
    right = (end[0] - head * math.cos(angle + 0.45), end[1] - head * math.sin(angle + 0.45))
    draw.polygon([end, left, right], fill=FRAME)


def _badge(draw, center, number, font, radius):
    cx, cy = center
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=FRAME)
    draw.text((cx, cy), str(number), font=font, fill=BADGE_TEXT, anchor="mm")


def annotate(image, annotations, ref="", title=""):
    """A new image: `image` with the annotations drawn, a caption strip, and the banner on top."""
    Image, ImageDraw, _ = _font.require_pillow()
    canvas = image.convert("RGB")
    draw = ImageDraw.Draw(canvas)
    width, height = canvas.size
    radius = 14
    badge_font = _font.load(16, "bold")
    for n, item in enumerate(annotations, 1):
        x, y, w, h = item["box"]
        draw.rectangle([x, y, x + w - 1, y + h - 1], outline=FRAME, width=LINE)
        if item["arrow"]:
            _arrow(draw, tuple(item["arrow"]), _nearest_point(item["box"], item["arrow"]))
        cx = min(max(x, radius), width - radius)
        cy = min(max(y, radius), height - radius)
        _badge(draw, (cx, cy), n, badge_font, radius)

    caption_font = _font.load(18)
    pad = 14
    lines = []
    for n, item in enumerate(annotations, 1):
        _font.warn_missing(item["label"])
        lines.extend(_font.wrap(f"{n}. {item['label']}", caption_font, width - 2 * pad))
    line_height = 26
    caption_height = 2 * pad + line_height * len(lines)

    banner_image = _font.render_banner(width, ref, title) if ref or title else None
    top = banner_image.height if banner_image else 0
    out = Image.new("RGB", (width, top + height + caption_height), CAPTION_BG)
    if banner_image:
        out.paste(banner_image, (0, 0))
    out.paste(canvas, (0, top))
    text_draw = ImageDraw.Draw(out)
    for i, line in enumerate(lines):
        text_draw.text(
            (pad, top + height + pad + i * line_height), line, font=caption_font, fill=CAPTION_TEXT
        )
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", help="the screenshot (PNG)")
    parser.add_argument("--spec", required=True, help="JSON file of annotations")
    parser.add_argument("--out", required=True, help="the annotated PNG to write")
    parser.add_argument("--ref", default="", help="ticket reference shown in a top banner")
    parser.add_argument("--title", default="", help="short title shown in the top banner")
    args = parser.parse_args(argv)

    Image, _, _ = _font.require_pillow()
    if not os.path.isfile(args.image):
        _font.die(f"screenshot not found: {args.image}")
    _font.require_out_dir(args.out)
    try:
        with open(args.spec, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        _font.die(f"cannot read the spec {args.spec}: {e}")
    image = Image.open(args.image)
    try:
        annotations = parse_spec(raw, image.size)
    except ValueError as e:
        _font.die(f"invalid spec {args.spec}: {e}")
    out = annotate(image, annotations, args.ref, args.title)
    out.save(args.out)
    print(f"{args.out}: {out.width}×{out.height}, {len(annotations)} annotation(s)")


if __name__ == "__main__":
    main()
