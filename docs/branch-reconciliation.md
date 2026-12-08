# Reconcile template branches

Leave **Include all branches** unchecked when creating a repository with
GitHub's **Use this template**. GitHub copies the default branch, `develop`.
Run `make setup` before adding commits so it can create `main` from the same
initial commit.

Select **Include all branches** only if you need another branch's snapshot.
GitHub gives each copied branch its own initial commit. Those commits have
no common ancestor, so run branch reconciliation before opening a pull
request between `main` and `develop`. [GitHub's template documentation](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template)

## Initialize the repository before making commits

Clone the generated repository and run `make setup` from its root. It installs the
local tooling and hooks, reconciles branches on a GitHub.com `origin`, and then
applies the rulesets if `gh` has repository admin access. A reconciliation error
stops setup before ruleset application. `make init` is an alias for
`make setup`. Use `make setup-local` to configure only the checkout. For a
non-GitHub origin, run `make reconcile-branches` explicitly.

Run `make reconcile-branches` to repeat just the branch step. The target calls
[`eng/scripts/reconcile_branches.py`](../eng/scripts/reconcile_branches.py), which you
can also run directly with Python 3.10 or later.

```sh
python3 eng/scripts/reconcile_branches.py
```

The script uses Git and the credentials for `origin`. A repository with an
`origin` needs network access for the fetch if that remote is hosted. A push
requires permission to create the missing branch or update `main`. Run initialization
before applying branch rules that would block the push.

## GitHub authentication

- **Git fetch and push.** Configure credentials for the URL shown by
  `git remote get-url origin`. Use a GitHub SSH key for an SSH URL or
  HTTPS credentials with push access for an HTTPS URL. If you use GitHub CLI
  for HTTPS Git credentials, run `gh auth setup-git --hostname github.com`
  after signing in. Check that Git can reach the remote with
  `git ls-remote origin`. This checks read access. Branch reconciliation
  also needs permission to create or update the branch on GitHub.
- **Ruleset administration.** [Install GitHub CLI](https://cli.github.com/)
  and make sure `gh` is on your PATH. For interactive use, run
  `gh auth login --hostname github.com` with an account that has admin access
  to the new repository. An existing valid CLI login is sufficient. In
  automation, provide a current token for that repository through `GH_TOKEN`
  in the same environment that runs Make. The token must permit repository
  administration writes. `GH_TOKEN` takes precedence over the saved login.
  See the [login](https://cli.github.com/manual/gh_auth_login) and
  [environment](https://cli.github.com/manual/gh_help_environment) documentation.

Check the active CLI credentials and the account's repository role:

```sh
gh auth status --hostname github.com
gh api repos/OWNER/REPO --jq '.permissions.admin // false'
```

Replace `OWNER/REPO` with the new repository. Setup expects the second command
to print `true`. If the token has restricted permissions, it must also allow
the write requests. A GitHub browser session alone does not authenticate
`gh`. If `gh` is missing, unauthenticated, or reports that the account lacks
admin access, setup skips ruleset application. Once credentials are ready,
rerun `make setup` or run `make rulesets-apply` from the repository root.

## What changes on `origin`

The script fetches all branch tips from `origin`, even after a single-branch
clone. It uses the actual remote branches to decide what to do.

| Fetched branches | Result |
| --- | --- |
| `develop` exists and `main` is missing | Create `main` at the same commit. |
| `main` exists and `develop` is missing | Create `develop` at the same commit. |
| `main` and `develop` have unrelated initial commits | Move `main` to the `develop` commit. Its files become the `develop` snapshot. |
| `main` and `develop` already share history | Finish without a push. They can be at different commits. |
| Neither `main` nor `develop` exists | Stop and report the missing branches. |
| No `origin` is configured | Skip reconciliation so a local repository can still run setup. |

Other branches copied by GitHub keep their original histories. If you want to
keep a reference to the copied `main` snapshot, fetch and save its initial
commit before running initialization.

```sh
git fetch origin main
git branch main-template-snapshot FETCH_HEAD
```

## Preflight and recovery

Before any push, the script requires full history and checks that each fetched
branch still points to a root commit. When creating a missing branch, setup
also accepts a `dependabot/` branch based on the initial commit of the
existing `main` or `develop`. This allows dependency update PRs that open
before setup. Reconciliation leaves those branches intact.

The preflight also compares every local branch tip and
the current checkout, including a detached `HEAD`, with those fetched tips.
If it finds extra commits, the error names the affected refs and commit IDs.
Keep those commits and reconcile the branches manually. After both branches
share history, setup can continue to the ruleset step.

The script checks Git history. An amended or replaced root commit still looks
like an initial commit, so run initialization before amending any generated commits.
For a shallow clone, run `git fetch --unshallow origin` and retry.

The push uses an explicit Git lease. A new branch must still be absent, and an
existing `main` must still match the commit the script checked. Git rejects the
push if that branch changes. The script refreshes the remote-tracking refs after
a successful push. It requires a single matching fetch and push URL on `origin`
so the push goes to the remote it inspected. A rejected push reports Git's
error. Check the branch permissions or fetch and review concurrent changes
before retrying. The target can be rerun after a successful push if a later
fetch or setup step fails. [Git push documentation](https://git-scm.com/docs/git-push)

The script updates the remote branch and refreshes remote-tracking refs. Your
local branch pointers, index, and working files stay as they were. If you had
already created a local `main` from the unrelated snapshot, save it under a
different name and check out the reconciled branch. Commit or stash any local
edits you want to keep before switching.

```sh
git branch -m main main-template-snapshot
git switch --track -c main origin/main
```

Use an unused backup name. If you cloned with `--single-branch` and `main` was
outside the fetch configuration, run `git remote set-branches --add origin main`
and `git fetch origin` before switching.

## Verify the initialization workflow

`make branch-reconciliation-test` exercises both creation cases, unrelated
history, repeat runs, and preflight failures against temporary local Git
repositories. `make ci` and `make acceptance` run those tests using local
fixtures.
