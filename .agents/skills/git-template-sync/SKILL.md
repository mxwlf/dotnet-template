---
name: git-template-sync
description: Compare or port selected Git template changes between SHA-256 and SHA-1 repositories or into a derived project while preserving its customizations.
---

# Sync selected template changes

1. Identify the source, requested change and destination. Check each with
   `git -C DIR status --short --branch`, `git -C DIR rev-parse --show-object-format`
   and `git -C DIR rev-parse --verify 'REF^{commit}'`. Record the resolved
   commits. Use the project's pinned baseline when available. Never infer
   format or upstream from a directory name.
2. Review the source change with `git -C SOURCE diff BASE TIP -- PATH` using
   two source revisions. Compare the result to the destination. Across
   formats, export the chosen files at each pinned commit to separate
   temporary directories with `git archive` and compare them with
   `git diff --no-index -- SOURCE_DIR TARGET_DIR` (exit 1 means differences).
   Do not merge unrelated histories or cherry-pick across object formats.
3. For .NET, read the [baseline guide](../../../eng/docs/security-baseline.md#comparing-the-git-baseline).
   Resolve the repository ID and SHA-1 commit pinned in
   `.github/workflows/baseline-drift.yml`. Against a clean checkout at that
   revision, run `.venv/bin/python eng/scripts/check_git_baseline.py --baseline DIR`
   from the .NET root. Compare skills and setup separately because the script
   checks only selected shared settings. Preserve the .NET hooks, analyzer
   and coverage gates. Change the pin only for a reviewed baseline update.
4. For a comparison, stop with a list of missing changes and intentional
   differences. For a requested port, work on a topic branch from the
   destination's integration branch. Preserve local edits, format-specific
   instructions, project checks, release logic and repository settings.
   Apply only the selected changes. Trace Make targets to their scripts,
   tests, hooks, workflows, ruleset check names and documentation.
5. Follow the destination's [build and test conventions](../../../README.md#build-and-test-conventions).
   Check `git diff --check`, run relevant tests and `make check`. Run
   `make ci` when appropriate and review any hook edits. If Actions changed,
   follow the [lock verification procedure](../../../eng/docs/security-baseline.md).
   Avoid `make setup` as a test because it can change the remote.

Report the source commit, destination branch, changes carried over, deliberate
differences and checks run. Flag any unresolved conflicts or untested paths.
