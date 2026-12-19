# Engineering operations

Run Make targets from the repository root. Keep automation in `eng/scripts/`,
its Python tests in `eng/tests/`, and analyzer configuration in `eng/analyzers/`.
The [development dependencies](requirements-dev.txt) support local checks.

- [Branch setup and recovery](docs/branch-reconciliation.md)
- [Branch protection](docs/branch-policies.md)
- [Security and dependency checks](docs/security-baseline.md)
- [Integration and release](docs/integration-release.md)
- [Package metadata and SBOM](docs/package-metadata-sbom.md)
- [Release bundles](docs/release-contract.md)
- [Agent skills](docs/agent-skills.md)

Keep project tests in [test/](../test/) and project documentation in
[docs/](../docs/). DocFX also publishes the two packaging and release guides
directly from `eng/docs/`.
