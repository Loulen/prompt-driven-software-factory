# Git flow of this repo

How this repo (the PDSF skills) branches, merges and verifies. The skill
[`git-flow`](../../skills/git-flow/SKILL.md) is the flow PDSF installs in a *project*; this file is
the flow of PDSF itself.

## Branches

- `main`: what `install.sh` and the plugin ship. Reached only by a PR, merged by a person.
- `integration/<ticket>-<slug>`: one per story, from `main`. Its tickets merge into it; it reaches
  `main` by a PR.
- `feature/<ticket>-<slug>`: one ticket, from `main` or from the `integration/*` of its story. A
  ticket of a story merges into its `integration/*` once UNIT and INTEGRATION are green, its Feature
  Path is green and no finding is blocking; never into `main`.

## Verification levels

The pipelines and the skills name a level (ADR-0007); this table gives this repo's command for each.
One command, `make test SCOPE=<level>`, fails fast: the first red step stops it. Needs `sh`, `git`,
`make`, `python3` and `node` 18+.

| Level | Command | What it runs | When, where |
| --- | --- | --- | --- |
| UNIT | `make test SCOPE=UNIT` | `make lint` (each `skills/*/SKILL.md` has a frontmatter with `name` and `description`, `name` is its folder; every relative link of a Markdown file points to an existing file), then the unit tests of `test/` (stdlib `unittest`) | While implementing, locally, a few seconds |
| INTEGRATION | `make test SCOPE=INTEGRATION` | UNIT, then the tutorial's suite (`tutorial/test/run.sh`) | Once per ticket on its final SHA, locally, under a minute |
| FULL | the CI of the PR to `main` (`.github/workflows/ci.yml`) | The `lint` check, then `make test SCOPE=FULL` (everything above) | Once per story, before the merge to `main`. The repo is public: CI minutes are free. A PR to `main` merges only with green checks (`gh pr checks <pr>`) |

`make lint` alone (or `python3 scripts/lint.py [FILE...]` on some files) gives the frontmatter and
link check in a second; a problem prints as `path:line: message`.
