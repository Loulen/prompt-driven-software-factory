#!/usr/bin/env python3
"""Lint of the skills repo: each skill's frontmatter and the relative links of the Markdown files.

    python3 scripts/lint.py          # the whole repo (what the CI of a PR to main runs)
    python3 scripts/lint.py FILE...  # only these files (the files of a delta, for instance)

Checks:
  * every skills/<name>/SKILL.md opens on a frontmatter (`---` ... `---`) with a non-empty `name`
    and `description`, and `name` is the folder's name;
  * every relative link of a Markdown file (`[text](path)`, `![alt](path)`, `[id]: path`) points
    to an existing file or folder. URLs, `mailto:` and same-page anchors are not checked; code
    blocks and code spans are skipped.

Prints one line per problem, `path:line: message`, and exits 1 if there is any. Under GitHub Actions
(GITHUB_ACTIONS=true) each problem is also an `::error` annotation on its file. Stdlib only.
"""

import os
import re
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REQUIRED_FIELDS = ("name", "description")

FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(?:.+?)\1")
INLINE_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
REFERENCE_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
KEY = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")


def frontmatter_problems(path, text):
    """Problems of a SKILL.md's frontmatter, as (line, message)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return [(1, "no frontmatter: the file must open on a `---` line")]
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return [(1, "frontmatter not closed: no second `---` line")]
    fields, current = {}, None
    for line in lines[1:end]:
        match = KEY.match(line)
        if match:
            current = match.group(1)
            value = match.group(2).strip()
            fields[current] = "" if re.fullmatch(r"[>|][+-]?", value) else value.strip("\"'")
        elif current and line[:1] in (" ", "\t"):
            fields[current] = (fields[current] + " " + line.strip()).strip()
    problems = [(1, f"frontmatter lacks `{field}`") for field in REQUIRED_FIELDS if not fields.get(field)]
    folder = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if fields.get("name") and fields["name"] != folder:
        problems.append((1, f"frontmatter `name: {fields['name']}` differs from the folder `{folder}`"))
    return problems


def link_targets(text):
    """The link targets of a Markdown text outside code, as (line, target)."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not line.strip()[len(marker):]:
                fence = None
            continue
        if fence is not None:
            continue
        line = CODE_SPAN.sub("", line)
        for match in INLINE_LINK.finditer(line):
            yield number, match.group(1)
        match = REFERENCE_DEF.match(line)
        if match:
            yield number, match.group(1)


def link_problems(path, text, root=REPO):
    """Relative links of a Markdown file whose target does not exist, as (line, message)."""
    problems = []
    for number, target in link_targets(text):
        target = target.strip("<>").strip()
        if not target or target.startswith("#") or SCHEME.match(target):
            continue
        relative = target.split("#", 1)[0].split("?", 1)[0]
        if not relative:
            continue
        base = root if relative.startswith("/") else os.path.dirname(os.path.abspath(path))
        resolved = os.path.normpath(os.path.join(base, relative.lstrip("/")))
        if not os.path.exists(resolved):
            problems.append((number, f"broken link: `{target}` (no such file)"))
    return problems


def repo_files():
    """Tracked and untracked, non-ignored files of the repo."""
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPO, check=True, capture_output=True, text=True,
    ).stdout
    return [os.path.join(REPO, name) for name in out.split("\0") if name]


def is_skill(path, root=REPO):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    return re.fullmatch(r"skills/[^/]+/SKILL\.md", rel) is not None


def lint(paths, root=REPO):
    """Every problem of these files, as `path:line: message` lines, the path relative to `root`."""
    report = []
    for path in sorted(set(os.path.abspath(p) for p in paths)):
        if not path.endswith(".md") or not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        problems = frontmatter_problems(path, text) if is_skill(path, root) else []
        problems += link_problems(path, text, root)
        rel = os.path.relpath(path, root)
        report += [f"{rel}:{line}: {message}" for line, message in sorted(problems)]
    return report


def main(argv):
    paths = argv or repo_files()
    report = lint(paths)
    annotate = os.environ.get("GITHUB_ACTIONS") == "true"
    for line in report:
        print(line)
        if annotate:
            path, number, message = line.split(":", 2)
            print(f"::error file={path},line={number}::{message.strip()}")
    if report:
        print(f"lint: {len(report)} problem(s)", file=sys.stderr)
        return 1
    print("lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
