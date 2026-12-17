"""Embedded fonts, the banner and the text helpers shared by the capture scripts.

The fonts ship in ../fonts/ and are loaded by path: the scripts never look up a host font, so
accents and symbols (é, ✔, ⚠, ⚡, →) render the same on every machine. A glyph the font lacks
(colour emoji) is reported on stderr instead of silently drawn as a box.
"""

import os
import struct
import sys

FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts")
FONT_FILES = {
    "regular": "DejaVuSans.ttf",
    "bold": "DejaVuSans-Bold.ttf",
    "mono": "DejaVuSansMono.ttf",
}

BANNER_BG = (17, 24, 39)
BANNER_REF = (250, 204, 21)
BANNER_TEXT = (243, 244, 246)
ELLIPSIS = "…"


def die(message, code=2):
    """Print `message` on stderr and exit with `code`."""
    print(f"error: {message}", file=sys.stderr)
    sys.exit(code)


def require_pillow():
    """Import Pillow or exit with an install hint."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        die("Pillow is missing: install it (pip install pillow, or apt install python3-pil)")
    return Image, ImageDraw, ImageFont


def font_path(style="regular"):
    """Absolute path of an embedded font file (`regular`, `bold` or `mono`)."""
    return os.path.normpath(os.path.join(FONTS_DIR, FONT_FILES[style]))


def load(size, style="regular"):
    """The embedded font `style` at `size` px, as a Pillow FreeTypeFont."""
    _, _, ImageFont = require_pillow()
    path = font_path(style)
    if not os.path.isfile(path):
        die(f"embedded font missing: {path} (reinstall the walkthrough-capture skill)")
    return ImageFont.truetype(path, size)


_CMAPS = {}


def _cmap_ranges(path):
    """Code point ranges [(first, last)] mapped to a real glyph by the font's Unicode cmap."""
    with open(path, "rb") as f:
        data = f.read()
    num_tables = struct.unpack_from(">H", data, 4)[0]
    cmap_offset = None
    for i in range(num_tables):
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        if tag == b"cmap":
            cmap_offset = offset
    if cmap_offset is None:
        return []
    _, count = struct.unpack_from(">HH", data, cmap_offset)
    subtables = {}
    for i in range(count):
        platform, encoding, offset = struct.unpack_from(">HHI", data, cmap_offset + 4 + 8 * i)
        subtables[(platform, encoding)] = cmap_offset + offset
    for key in ((3, 10), (0, 4), (3, 1), (0, 3)):
        if key in subtables:
            start = subtables[key]
            fmt = struct.unpack_from(">H", data, start)[0]
            if fmt == 12:
                return _format12(data, start)
            if fmt == 4:
                return _format4(data, start)
    return []


def _format12(data, start):
    groups = struct.unpack_from(">I", data, start + 12)[0]
    ranges = []
    for i in range(groups):
        first, last, _ = struct.unpack_from(">III", data, start + 16 + 12 * i)
        ranges.append((first, last))
    return ranges


def _format4(data, start):
    seg_count = struct.unpack_from(">H", data, start + 6)[0] // 2
    ends = struct.unpack_from(f">{seg_count}H", data, start + 14)
    starts_at = start + 16 + 2 * seg_count
    starts = struct.unpack_from(f">{seg_count}H", data, starts_at)
    deltas = struct.unpack_from(f">{seg_count}h", data, starts_at + 2 * seg_count)
    range_offsets_at = starts_at + 4 * seg_count
    range_offsets = struct.unpack_from(f">{seg_count}H", data, range_offsets_at)
    ranges = []
    for i in range(seg_count):
        if starts[i] == 0xFFFF:
            continue
        for code in range(starts[i], ends[i] + 1):
            if range_offsets[i] == 0:
                glyph = (code + deltas[i]) & 0xFFFF
            else:
                at = range_offsets_at + 2 * i + range_offsets[i] + 2 * (code - starts[i])
                glyph = struct.unpack_from(">H", data, at)[0]
                glyph = (glyph + deltas[i]) & 0xFFFF if glyph else 0
            if glyph:
                if ranges and ranges[-1][1] == code - 1:
                    ranges[-1] = (ranges[-1][0], code)
                else:
                    ranges.append((code, code))
    return ranges


def covers(char, style="regular"):
    """Whether the embedded font `style` has a glyph for `char`."""
    path = font_path(style)
    if path not in _CMAPS:
        _CMAPS[path] = _cmap_ranges(path)
    code = ord(char)
    return any(first <= code <= last for first, last in _CMAPS[path])


def missing_glyphs(text, style="regular"):
    """The distinct printable characters of `text` the embedded font cannot draw, in order."""
    missing = []
    for char in text:
        if char.isspace() or not char.isprintable() or char in missing:
            continue
        if not covers(char, style):
            missing.append(char)
    return missing


def warn_missing(text, style="regular"):
    """Warn on stderr about characters of `text` that would render as an empty box."""
    missing = missing_glyphs(text, style)
    if missing:
        listed = " ".join(f"{c} (U+{ord(c):04X})" for c in missing)
        print(
            f"warning: the embedded font has no glyph for {listed}; they render as boxes."
            " Replace them (colour emoji are not covered).",
            file=sys.stderr,
        )
    return missing


def require_out_dir(path):
    """Exit with a message when the folder that should receive `path` does not exist."""
    folder = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(folder):
        die(f"output folder does not exist: {folder}")


def fit(text, font, width):
    """`text` cut with an ellipsis so it fits in `width` px with `font`."""
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + ELLIPSIS) > width:
        text = text[:-1]
    return text.rstrip() + ELLIPSIS


def wrap(text, font, width):
    """`text` split into lines no wider than `width` px (word wrap, long words broken)."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if font.getlength(candidate) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            line = ""
            for char in word:
                if font.getlength(line + char) > width and line:
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return lines


def render_banner(width, ref="", title="", height=48):
    """A Pillow image `width`×`height`: the reference in bold yellow, then the title."""
    Image, ImageDraw, _ = require_pillow()
    warn_missing(ref, "bold")
    warn_missing(title)
    image = Image.new("RGB", (width, height), BANNER_BG)
    draw = ImageDraw.Draw(image)
    size = max(12, height * 5 // 12)
    bold, regular = load(size, "bold"), load(size, "regular")
    pad = height // 3
    x = pad
    y = (height - size) // 2 - size // 10
    available = width - 2 * pad
    if ref:
        ref_text = fit(ref, bold, available)
        draw.text((x, y), ref_text, font=bold, fill=BANNER_REF)
        x += bold.getlength(ref_text)
        available -= bold.getlength(ref_text)
    if title:
        title_text = fit((" · " if ref else "") + title, regular, available)
        draw.text((x, y), title_text, font=regular, fill=BANNER_TEXT)
    return image
