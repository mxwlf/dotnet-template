---
name: git-template-setup
description: Set up a checkout, initialize a new repository generated from this Git template, or diagnose make init, hook installation, and main/develop reconciliation failures.
---

# Set up a template checkout

Run from the repository root. Read the [requirements](../../../README.md#requirements)
and [branch recovery guide](../../../eng/docs/branch-reconciliation.md) before changing a remote.
Check the SDK with `make check-dotnet` against `global.json`. The .NET build
uses full Git history for versioning.

1. Check `git status --short --branch`, `git rev-parse --show-object-format`
   and `git remote`. Inspect the fetch and push destinations privately. Report
   only host and repository, never credentials. For a new GitHub repository,
   choose the intended hash format, leave **Include all branches** unchecked
   and clone before adding commits.
2. Choose the operation the user requested.
   - **Local development or hook repair** — Run `make setup-local`. Check
     `git config --show-origin --get core.hooksPath` and `make check`, then stop.
   - **Diagnosis** — Inspect the failing step without rerunning provisioning.
     Use `git ls-remote --heads origin` if configured. This tests read access
     only. Check `git rev-parse --is-shallow-repository` before judging history.
     Report the cause and proposed fix, then stop.
   - **Provision a new repository** — For GitHub.com, check Git push access
     separately from `gh auth status --hostname github.com` and
     `gh api repos/OWNER/REPO --jq .permissions.admin`. Substitute the verified
     repository. Without admin access, setup can skip rulesets and scans.
3. Before provisioning or repairing branches, inspect `git ls-remote --heads origin`
   if available. Reconciliation creates a missing branch from the other and
   leaves shared history alone. If both initial branches exist with unrelated
   histories, save the old `main` tip and confirm its replacement with `develop`
   before proceeding.
   - Run `make setup` (alias `make init`) for provisioning. On GitHub.com it
     reconciles branches, applies rulesets and attempts eligible scans. With
     other hosts or no origin it only sets up the checkout.
   - For branch repair alone, run `make reconcile-branches`. If either command
     reports extra work, identify the refs and stop for manual reconciliation.
     Never reset, delete bot branches or force a push to get past the guard.
4. After reconciliation, verify both remote heads. Fetch each by name with
   `git fetch origin BRANCH` and record `git rev-parse FETCH_HEAD` after each
   fetch. A commit from `git merge-base DEVELOP_OID MAIN_OID` proves shared
   history. Report hook status, branch ancestry, rulesets and each scan
   separately, including skips.
