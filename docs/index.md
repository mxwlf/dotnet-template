# Build and test a .NET library

The [foundation template](https://github.com/mxwlf/dotnet-template) provides
a pinned SDK, shared analyzers, and a repeatable release process.
The example library turns selections like
`8, 3-5, 4` into a sorted sequence of distinct page numbers.

## Run the tests

Check the [prerequisites](https://github.com/mxwlf/dotnet-template#requirements),
then run the unit tests and the complete CI checks from the repository root.
The unit tests use a simulated document catalog.

```sh
make test-unit
make ci
```

## Select document pages

If you know the page count, use [PageRange](xref:Library.Example.PageRange)
to validate the selection. If a remote catalog owns that information, use
[DocumentPageSelector](xref:Library.Example.DocumentPageSelector).
The [page selection guide](../src/library.example/README.md) shows both approaches, including
how to handle a missing document and test with a substitute catalog.

## Prepare a release

1. [Define package metadata and generate a software bill of materials](../eng/docs/package-metadata-sbom.md).
2. [Bundle the finished files and verify the accepted candidate](../eng/docs/release-contract.md).
