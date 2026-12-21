# Prompt Driven Software Factory (PDSF)

An agentic software factory: a set of Claude Code skills (`/…` commands) plus a bootstrap skill
(`/build-factory`) that wire a clear process — from business need to deployment — into a repo.
This glossary is the language the factory's own skills and docs must speak.

## Language

### Backlogs

**Business backlog**:
Human-owned user stories — the "what" and "why", upstream of design.
_Avoid_: product backlog

**Technical backlog**:
Agent-owned, self-contained work items — the "how", produced by design and consumed by agents.

**Ticket**:
A self-contained, agent-grabbable unit of technical work on the technical backlog, produced by
`/to-tickets`. Its concrete backend may be a GitHub/GitLab issue or a local markdown file.

### Design & artifacts

**Grilling**:
A design session that resolves decisions one at a time and writes them down — the project-context
bootstrap (`build-factory` context mode) and per-story design (`grill-with-docs`). The grilling
sessions are the only writers that **add or amend** `CONTEXT.md` and the ADRs; `/clean-context`
prunes them (ADR-0005); every other flow only reads them.

**Named counterfactual**:
The gate a context text (ADR, glossary sentence, code comment) must pass to be written or kept:
name the wrong-but-plausible action X an agent would take without it, uncaught by compiler, tests,
or a reading of the code. Defined in `domain-modeling`'s `ADR-FORMAT.md`; enforced retroactively
by `/clean-context`.

**Spec**:
The synthesised requirements document produced by `/to-spec` on the technical backlog, bridging
grilling output into sliceable work.
_Avoid_: PRD

**Vertical slice**:
A thin path cut through every layer end-to-end, demoable on its own — the unit `/to-tickets`
produces.
_Avoid_: tracer bullet (same idea; prefer "vertical slice")

### Testing

**Agentic test**:
Apex of the test pyramid: a subagent drives the **real running system** through its **primary
surface** — the UI for a web app, the cloud CLI for infra, the warehouse for a data pipeline —
along a journey, probing internals only when the surface isn't enough. It sits **above
end-to-end tests** — the QA pass, performed by an agent instead of a human.

**Feature Path (FP)**:
The executable nominal journey carried by a ticket; the sub-ticket → integration auto-merge gate.
Throwaway — it lives and dies with the ticket.

**Happy Path (HP)**:
A curated, cross-cutting journey (**at most 3**) under `docs/test-scenarios/`, run and reported at
the integration → develop merge.

**Verification level**:
One of three named depths of the automated checks a repo runs below the agentic tests:
**UNIT** (what the diff touches, while implementing), **INTEGRATION** (what the diff can break,
once per ticket on its final SHA), **FULL** (everything, once per story before the merge to the
main branch). Pipelines and skills name the level, never a command: each repo's
`docs/agents/git-flow.md` maps a level to its command and says where it runs (locally or in the
CI of the PR) (ADR-0007).
_Avoid_: gate, scoped, fast (former core make targets)

### Branching

**Integration branch**:
`integration/<business-ref>-<slug>`, one per business story, named after the business item. Holds
the grilling output and accumulates the story's sub-tickets before a human merge to `develop`.

**Changelog fragment**:
`changelog.d/<ticket>-<slug>.md`, written by a ticket instead of the changelog itself: the semver
level it asks for, then its entry. The release step on the main branch assembles the fragments
into the version's entry, so two branches never edit the same lines.

### Context layout

**Context**:
A bounded domain with its own `CONTEXT.md` + ADRs. Most repos have one.

**Context map**:
`CONTEXT-MAP.md` at the repo root — the *single-repo* multi-context mechanism; it lists each
context and how they relate. (A monorepo uses factories instead; see below.)

**Factory**:
A self-contained install of PDSF — skills + domain docs + wiring — for one context. In a monorepo
it lives at `.factory/<context>/`, shared by that context's sub-projects. See ADR-0003.

**Member sub-project**:
A monorepo sub-project wired to a factory by relative symlinks; it shares that factory's skills and
domain, and loads nothing at the monorepo root.

### Onboarding

**Tutorial**:
The guided walkthrough that teaches a newcomer to install PDSF and build a factory (then, as an
optional bonus, ship a first feature with it), on a throwaway **tutorial workspace** seeded from the
**tutorial fixture**. One path, ~10 minutes, zero tokens. It ships with PDSF but is not a skill a
factory installs. See ADR-0006.
_Avoid_: tour (PDO's word for its in-app walkthroughs), demo, tutorial mode (retired: there is one path)

**Simulated harness**:
The tutorial's stand-in for an agent harness (Claude Code look-alike): a prompt, `/help`, slash
commands, arrow-key choices, file diffs. It replays **simulated steps**; it never calls a model. It
is hosted inside the tutorial app next to a **tutorial shell**, so typing `claude` in the tutorial
never launches the learner's real agent.

**Tutorial shell**:
The tutorial app's fake shell prompt where the learner types the real deterministic commands
(`curl … install.sh | sh`, `code .`, `claude`); those commands run for real on the workspace.

**Coach**:
The tutorial's one-voice guide: at most two lines per step and one call to action. Every step is
either a **do** step (the learner types a command or a prompt) or a **read** step (the learner reads
the coach's line, then moves on).

**Tutorial playground**:
A proof-of-concept browser surface for the same tutorial: a static, IDE-like page (file explorer,
git graph, simulated terminal) playing the same scenario and recordings in memory. Being compared
with the terminal tutorial; not the default.

**Simulated step**:
A tutorial step whose agent work is replayed from a recording of a real run — zero tokens, known
output — and always flagged as simulated to the learner. Deterministic steps (install, git,
checks) are never simulated: they run for real.

**Tutorial fixture**:
`blackbelt-lite`, a small public-safe rewrite of Ippon's Blackbelt domain (disciplines, belts,
mentor-validated objectives) that the tutorial builds a factory on.

## Principles

**Guided, not gated**:
The factory keeps the user oriented rather than enforcing its pipeline — self-aware of the current
phase, always signposting the next step, never blocking. See ADR-0001.

**Expert in the loop**:
The human supervises as a domain/technical expert concentrated in design and validation, not as a
step-by-step operator of the agents.
