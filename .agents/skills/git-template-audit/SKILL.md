---
name: git-template-audit
description: Audit GitHub rulesets, CodeQL and secret scanning for a Git template repository, or diagnose missing required checks and blocked pull requests.
---

# Audit protection and checks

Keep the audit read-only. Confirm the GitHub repository and, for a PR, its
base and latest head. Substitute the verified `OWNER/REPO` and PR number below.
For a single failure, run only the relevant checks.

- **Branch policy** — Compare [branch policies](../../../eng/docs/branch-policies.md)
  and `.github/rulesets/` with `make rulesets-diff REPO=OWNER/REPO`. Check
  repository settings separately with
  `gh api repos/OWNER/REPO --jq '{default_branch,allow_merge_commit,delete_branch_on_merge}'`.
  Expect `develop` as default and both switches enabled in the stock template.
- **Blocked PR** — Run
  `gh pr view NUMBER --repo OWNER/REPO --json baseRefName,headRefOid,reviewDecision,mergeStateStatus`
  and `gh pr checks NUMBER --repo OWNER/REPO`. Match required contexts and
  their provider against the rules for the base. The stock jobs are `ci`,
  `actions-lock`, `gitleaks`, `baseline-drift` and `nuget-audit`. For a
  [baseline failure](../../../eng/docs/security-baseline.md#comparing-the-git-baseline),
  check the pinned revision and reported differences. For a
  [NuGet failure](../../../eng/docs/security-baseline.md#nuget-audit-scope), distinguish
  restore errors from vulnerable packages and invalid suppressions.
  For missing jobs, inspect workflow triggers
  and job names. For failures, inspect the failed step on this head and
  redact secrets. Also check branch freshness, reviews, unresolved threads,
  merge method and signatures on `main`.
- **Native scans** — Follow the [security guide](../../../eng/docs/security-baseline.md#github-native-scanning).
  Read `gh api repos/OWNER/REPO --jq '.security_and_analysis.secret_scanning.status'`
  and `gh api repos/OWNER/REPO/code-scanning/default-setup --jq '{state,languages}'`.
  Check Actions for successful analysis or an existing custom workflow.
  Gitleaks passing does not establish either native scan's status. Treat
  hidden settings and denied requests as unknown.

Report each finding with evidence and the smallest corrective action. For
policy drift, identify which side should change first. Applying writes live
settings and exporting overwrites local definitions. Do neither during an
audit. Keep review bypasses and paid feature activation out of remediation
unless separately authorized.
