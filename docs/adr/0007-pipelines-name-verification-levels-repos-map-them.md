# Pipelines name verification levels; each repo maps them to commands

Without this ADR, a pipeline prompt or a skill would name a repo's command (`make scoped`,
`make gate`) and break in every repo that lacks it: the implementer then recomposed its checks by
hand in 13 Runs, picking its own depth. The pipelines are shared by every project of an instance;
the commands are not.

Three **verification levels** are the shared vocabulary: **UNIT** while implementing, **INTEGRATION**
once per ticket on its final SHA (beside the Feature Path), **FULL** once per story before the merge
to the main branch. A pipeline or a skill names a level. Each repo's `docs/agents/git-flow.md`
declares, per level, its command and where it runs: locally, or in the CI of the pull request when
CI minutes are free (public repo) and a local FULL would only cost machine time.

## Considered Options

- **Pipelines carry the commands, "if they exist"**. Rejected: silently a no-op where they don't.
- **Declare the levels in `AGENTS.md`**. Rejected: when and where each check runs is part of the git
  flow (which merge it guards), so it lives with it.
