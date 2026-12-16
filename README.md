# .NET foundation template

## Requirements

- **Git**, **GNU Make**, and a POSIX shell (on Windows, use Git Bash or WSL).
- **Python 3.10 or later** with `venv` and pip support. Setup uses `python3` by
  default. Check it with `make check-python`, or run `make setup PYTHON=python3.12`
  to select another installed interpreter.
- **.NET SDK** satisfying [`global.json`](global.json) for building and testing.
- **Network access** for the initial clone, hook installation, and .NET restore.
  This includes access to the Git remote, PyPI, GitHub hook repositories, Node.js,
  npm, Go, and NuGet dependency sources or approved mirrors.
- For a GitHub.com `origin`, configure Git fetch and push access. Install and
  authenticate **GitHub CLI (`gh`)** with repository admin access to apply
  rulesets. [GitHub authentication](docs/branch-reconciliation.md#github-authentication)

## Getting started

This repository is the shared .NET layer built on the Git template. It supplies
Git hooks, a pinned SDK and tools, analyzers, build and test conventions, and a
small release-bundle contract. It is a foundation for future NuGet library,
command-line application, and Aspire service templates.

Use the [agent skills](docs/agent-skills.md) for setup, pull request
troubleshooting, and syncing changes from the Git template.

The [example library](src/library.example/README.md) parses page ranges and
selects pages using a remote document catalog. The example can be
packed locally, but this repository has no active publishing workflow. A
specialized template decides what to build and where to distribute it.

Leave **Include all branches** unchecked when creating the repository from
the template. Clone it and run these commands from its root before adding
commits. Setup creates `main` from the initial `develop` commit.

```sh
make setup
make ci
```

`make setup` installs the pinned pre-commit tool in `.venv`, installs the hook
environments, and then activates the Git hooks. For a GitHub.com `origin`, it
reconciles `main` and `develop` before applying rulesets to that repository.
Setup reports when it skips rulesets because `gh` is unavailable or lacks admin
access. A reconciliation error stops setup before ruleset application. After
applying rulesets, setup attempts to enable
[eligible GitHub-native scans](docs/security-baseline.md#github-native-scanning). See
[branch reconciliation](docs/branch-reconciliation.md) for the safeguards.

For a checkout with no GitHub.com `origin`, `make setup` only configures local
tooling. `make init` is an alias for `make setup`. Use `make setup-local` to
configure only the checkout regardless of the remote.

`make reconcile-branches` runs just the branch step. Use
`make branch-reconciliation-test` to exercise the script with temporary local
Git repositories. `make ci` runs those tests, the common hooks, release-bundle
checks, a Release build with analyzers, analyzer configuration verification,
tests, and the coverage gate. GitHub Actions and Azure DevOps call the same
entry point for PRs. Pushes to `develop` run `make acceptance`, which starts
with the same checks and can be extended independently. A full Git history
is needed for versioning.

`make help` lists the targets. Bare `make`, `make all`, and `make build` build the solution. Use `make restore` for
solution dependencies and `make tools` for pinned tools. `make clean` removes compilation
output for the selected configuration and preserves test history and the virtual environment.
`make rebuild` cleans and then builds. `make clean-venv` removes just the environment.
`make distclean` (also `make deepclean`) removes all generated build and test output,
history, and the virtual environment. The common hooks include secret detection,
commit-message validation, and Markdown spelling. The .NET hook also builds and
tests staged .NET inputs at commit time; `make ci` runs those checks separately.

## Build and test conventions

- [`global.json`](global.json) selects the SDK and Microsoft Testing Platform.
- [`Directory.Build.props`](Directory.Build.props) and
  [`Directory.Build.targets`](Directory.Build.targets) set shared build,
  analyzer, and package defaults. Release builds treat warnings as errors.
- [`Directory.Packages.props`](Directory.Packages.props) and project lock files
  record package versions; [`.config/dotnet-tools.json`](.config/dotnet-tools.json)
  pins repository tools.
- `make test` runs projects in the solution that declare `IsTestProject`.
  Add each test project to the solution. The runner fails if an expected
  test executable is missing. It writes TRX and
  coverage reports under `artifacts/test-results/`.
- `make test-unit` and `make test-integration` select solution projects under
  `test/unit/` and `test/integration/`. Each writes to its own subdirectory of the
  results and history directories, preserving full-suite reports and history.
- `make lint` runs read-only hooks. `make check` adds the template tests, analyzer
  verification, solution tests and coverage. `make ci` also runs hooks that can fix files.
- `make coverage` merges the reports and enforces an 80% line-coverage floor by
  default; `COVERAGE_MIN_LINE` can change it.
- [`version.json`](version.json) and `Nerdbank.GitVersioning` derive versions from
  Git history. The CI checkouts fetch full history for this reason.

The unit suite covers range parsing, catalog substitution, and HTTP retries with
scripted responses. The [integration suite](test/integration/library.example.tests.integration/GitHubCatalogTests.cs)
uses the real HTTP client with a different GitHub raw directory for each
[fixture scenario](test/fixtures/document-catalog). Its tests are skipped for the
first pass. After the fixtures reach public `develop`, verify the raw JSON URLs,
remove the explicit skips, and run `make test`.

The [acceptance examples](test/acceptance/library.example.tests.acceptance/DocumentPageSelection.feature)
use `Reqnroll` to exercise the public document page selector with locally
supplied catalog data. `make test` runs both scenarios without network access
once dependencies are restored.

Both CI providers publish test and coverage results. GitHub Actions also
uploads the raw reports; Azure DevOps displays them in its test and coverage
views. Packaging and SBOM generation are optional targets, not foundation CI
requirements.

C# `using` directives go outside the file-scoped namespace, in one alphabetically
ordered block with no special priority for `System`. Release builds check both
ordering and spacing.

All classes and methods, including private and internal declarations and test code,
require XML documentation. Document parameters and return values and use
`<inheritdoc />` when a base member or interface supplies the documentation.
Release builds enforce comment presence and basic structure; reviewers must still
check that comments accurately explain the code. Generated code is excluded.
`make xml-documentation-test` verifies the rule against a small Release build.

The pinned JetBrains command-line inspections run as part of `make build`,
and therefore also run in pre-commit and CI. The shared
[`dotnet-template.slnx.DotSettings`](dotnet-template.slnx.DotSettings) file
provides Rider and the inspection gate with the same inspection severities.
The gate fails on JetBrains warnings and errors. It runs after the .NET build,
so plain `dotnet build` runs the Roslyn analyzers alone. Personal Rider settings
and tool versions can still affect editor findings.

When a dependency or project change affects analyzer rules, run
`make analyzers-sync` and commit the generated configuration with the change.
The pre-commit hook verifies the staged configuration when analyzer inputs
change. For Dependabot updates, regenerate after updating the PR from
`develop` and rerun CI before merging.

### Test logs and OpenTelemetry

`make test` saves application logs in each test's TRX result under
`Output/TextMessages`, including passing tests. Download the `ci-reports`
artifact to inspect them after a CI run. Each test project imports
[`TestTelemetry.props`](test/TestTelemetry.props). Register
`services.AddLogging(TestTelemetry.ConfigureLogging)` in a test's service
collection or use `LoggerFactory.Create(TestTelemetry.ConfigureLogging)`
when constructing the subject directly. Dispose the provider or factory
within the test so its output stays associated with that test.

To also send test traces, metrics, and structured application logs to a
local OpenTelemetry collector listening on the HTTP endpoint, run

```sh
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf make test
```

MTP exports test traces and metrics. Application logs include the test
name and xUnit ID. Set `OTEL_LOGS_EXPORTER=none` to disable the separate
log stream or `OTEL_SDK_DISABLED=true` to disable all OpenTelemetry export.
TRX capture works without a collector.

## Integration and release phases

PRs into `develop` run `make ci`. Each `develop` push runs `make acceptance`
on the integrated commit, builds an example candidate, and records evidence
after the package check passes. The [integration baseline](docs/integration-release.md)
defines the shared phase names and the golden-release contract. The `release`,
`publish`, and `record-release` targets are reserved for downstream projects.

## Release contract

See [the release contract](docs/release-contract.md) for the shared bundle,
its limitations, and the responsibilities of specialized templates. The
foundation neither publishes packages nor deploys applications. The previous
NuGet workflow is retained as [historical reference](examples/nuget-publish.yml.reference),
not as an enabled or ready-to-use publishing workflow.

Run `make package` (also `make pack`) to build the example NuGet packages and `make example-sbom`
to inventory the example. For a derived repository, use the
[package metadata and SBOM checklist](docs/package-metadata-sbom.md) to
configure the package identity and the scope of each deliverable.

## Branch protection

The committed [`protect-main` ruleset](.github/rulesets/protect-main.json)
and [`develop-protection` ruleset](.github/rulesets/develop-protection.json)
require the `ci` job on their respective branches. For a GitHub.com `origin`,
setup applies the rulesets after reconciling both branches when `gh` has admin
access. A future promotion process needs explicitly configured authority
to advance `main`. See the [ruleset guide](.github/rulesets/README.md) for
setup, admin bypass, merge method, and portability details. A project adding
required security checks must ensure they are configured and run on every
protected pull request before applying those requirements.

## License

[MIT](LICENSE). Update project-specific package metadata and copyright details
when adapting the example to another project.

Security onboarding and exception handling are documented in [the security baseline](docs/security-baseline.md).
