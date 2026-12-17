---
name: walkthrough-capture
description: Visual proof of a change - annotated screenshots (boxes, arrows, numbered callouts, caption), a walkthrough GIF recorded from the real journey (screen recording, not a slideshow) with a ticket banner, and a proof card for work with no user interface. Use whenever a test, a review or a delivery asks for annotated screenshots, a walkthrough GIF, a screen recording or visual evidence.
---

# Walkthrough capture

Three ready scripts turn a journey into visual proof. They draw text with the **DejaVu fonts
embedded in `fonts/`**, so accents and symbols (é, ✔, ✘, ⚠, ⚡, →, ★, ①) render the same on
every machine, whatever fonts the host has.

**Rules**

- **Never write your own Pillow (or other imaging) script** for this: call the scripts below. If
  one lacks something you need, say so in your report rather than working around it.
- **Never assemble a GIF from screenshots.** A walkthrough GIF comes from a **recording** of the
  real journey.
- Put `timeout 60` in front of every `playwright-cli` call: a hung browser must not hang the run.
- Colour emoji (🚀) are not in the font: the scripts warn on stderr; use a symbol it has (✔ ⚠ ⚡ ★).
- `<skill>` below is this skill's folder (where this `SKILL.md` lives); call the scripts by
  their path, e.g. `python3 <skill>/scripts/annotate.py`.

Requirements: `python3` with Pillow, `ffmpeg`/`ffprobe` (walkthrough), `playwright-cli` (to drive
the browser). A missing one stops the script with an install hint. `playwright-cli` command
names drift with its version: re-check with `playwright-cli --help`.

## 1. Annotated screenshots

Point at what the reader must look at: a numbered box per point of interest, optionally an arrow,
and a caption strip under the image listing `n. label`.

```bash
timeout 60 playwright-cli screenshot --filename=step-1.png
# box coordinates of an element, in CSS px (multiply by devicePixelRatio if the PNG is larger
# than the viewport):
timeout 60 playwright-cli eval "el => { const r = el.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round) }" e42
cat > step-1.json <<'EOF'
[
  {"box": [24, 96, 320, 48], "label": "Échéance dépassée: the badge turns red ⚠"},
  {"box": [880, 20, 120, 40], "label": "Save is enabled ✔", "arrow_from": [700, 300]}
]
EOF
python3 <skill>/scripts/annotate.py step-1.png --spec step-1.json --out step-1-annotated.png \
  --ref PROJ-12 --title "Overdue badge"
```

- `box` is `[x, y, width, height]` in the screenshot's pixels; it must lie inside the image.
- `arrow_from` (optional) draws an arrow from that point to the box.
- `--ref` / `--title` (optional) add the ticket banner on top.
- A malformed spec stops with a message naming the faulty entry; nothing is written.
- Keep labels short and factual: what to see, not how you got there.

## 2. Walkthrough GIF, recorded

Record the journey while you drive it, one chapter per step, then encode it.

```bash
timeout 60 playwright-cli resize 1280 800             # fix the viewport first
timeout 60 playwright-cli video-start journey.webm --size 1280x800   # same size as the viewport
timeout 60 playwright-cli video-show-actions          # callouts naming each action, on the video
timeout 60 playwright-cli video-chapter "1. Open the board"
#   ... drive step 1 ...
timeout 60 playwright-cli video-chapter "2. Open the task"
#   ... drive step 2 ...
timeout 60 playwright-cli video-stop
python3 <skill>/scripts/walkthrough.py --video journey.webm --ref PROJ-12 \
  --title "Overdue badge" --out walkthrough.gif
```

- Give `video-start` the viewport's size with `--size <width>x<height>`. Without it the video is
  fitted into 800×800: a 16:10 viewport leaves a grey band on the side and the text, scaled back
  up to `--width`, turns blurry.
- `video-chapter` per step of the journey (Feature Path step, scenario step), named like it.
- The script shortens still stretches (a wait keeps a short pause, not its full length), scales to
  `--width` (960) at `--fps` (10), draws the `ref · title` banner, holds the last frame
  (`--hold`, 1.5 s), caps the length (`--max-seconds`, 40) and loops forever.
  `--keep-waits` keeps still stretches at full length.
- It prints the result's facts (size, frames, duration, bytes). Over 8 MB it warns: re-run with a
  lower `--width` or `--fps`, or record a shorter journey.
- A missing or empty video stops it with a message: record again, do not fall back to screenshots.

## 3. No user interface: proof card

When the change has no screen (infrastructure, delivery, tests, a library), say so in your
report, give the command and its output as text, and make a proof card of each command that
proves it. The script **runs the command itself**, so the card is the transcript of a command
that actually ran.

```bash
python3 <skill>/scripts/proof_card.py --ref PROJ-12 --title "Migration applied" \
  --out proof-migrate.png -- make migrate-check
```

- Everything after `--` is the command (no shell: wrap pipes in `sh -c '…'`).
- The card shows the banner, `$ command`, the last `--lines` (60) lines of stdout + stderr, and
  `exit N · duration`, green on 0, red otherwise. The script's exit code is the command's.
- `--timeout` (300 s) stops a command that hangs (exit 124).

## Where the files go

Hand the PNGs and the GIF to whatever asked for the evidence (a report, a review, a pull request,
an output port), in journey order. Mention in the text what each image proves.
