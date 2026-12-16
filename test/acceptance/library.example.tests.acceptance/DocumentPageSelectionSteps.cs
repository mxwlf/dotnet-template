using Library.Example.Abstractions;
using Microsoft.Extensions.Logging;
using NSubstitute;
using Reqnroll;
using System.Globalization;

namespace Library.Example.Tests.Acceptance;

/// <summary>
/// Exercises the public page selector with a catalog populated by each scenario.
/// </summary>
[Binding]
#pragma warning disable CA1515 // Reqnroll discovers public binding classes.
public sealed class DocumentPageSelectionSteps
#pragma warning restore CA1515
{
    private readonly IDocumentCatalog _catalog = Substitute.For<IDocumentCatalog>();
    private IEnumerable<int>? _pages;
    private ArgumentOutOfRangeException? _selectionError;

    /// <summary>
    /// Sets the number of pages the catalog reports for the document.
    /// </summary>
    /// <param name="documentId">The catalog entry to populate.</param>
    /// <param name="pageCount">The number of pages in the document.</param>
    [Given("the catalog lists {string} as having {int} pages")]
    public void GivenTheCatalogListsTheDocument(string documentId, int pageCount) =>
        _catalog.GetPageCountAsync(documentId, Arg.Any<CancellationToken>()).Returns(pageCount);

    /// <summary>
    /// Requests a selection and records the returned pages or range error.
    /// </summary>
    /// <param name="expression">The requested page numbers and ranges.</param>
    /// <param name="documentId">The document to select pages from.</param>
    /// <returns>A task representing the selection.</returns>
    [When("I select {string} from {string}")]
    public async Task WhenISelectPagesAsync(string expression, string documentId)
    {
        using var logging = LoggerFactory.Create(TestTelemetry.ConfigureLogging);
        var selector = new DocumentPageSelector(_catalog, logging.CreateLogger<DocumentPageSelector>());
        try
        {
            _pages = await selector.SelectAsync(documentId, expression, TestContext.Current.CancellationToken);
        }
        catch (ArgumentOutOfRangeException error)
        {
            _selectionError = error;
        }
    }

    /// <summary>
    /// Verifies the complete selection in the expected order.
    /// </summary>
    /// <param name="pages">The expected page numbers in order.</param>
    [Then("the selected pages are")]
    public void ThenTheSelectedPagesAre(DataTable pages)
    {
        ArgumentNullException.ThrowIfNull(pages);
        Assert.Null(_selectionError);
        var expected = pages.Rows.Select(static row => int.Parse(row["Page"], CultureInfo.InvariantCulture));
        Assert.Equal(expected, _pages);
    }

    /// <summary>
    /// Verifies that the selector rejects an out-of-range selection.
    /// </summary>
    [Then("the selection is rejected as out of range")]
    public void ThenTheSelectionIsRejected() => Assert.NotNull(_selectionError);
}
