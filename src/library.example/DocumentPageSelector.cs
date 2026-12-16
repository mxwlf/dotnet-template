using Library.Example.Abstractions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace Library.Example;

/// <summary>
/// Selects pages using the document's size from a catalog.
/// </summary>
public sealed partial class DocumentPageSelector
{
    private const int PageCountEventId = 1001;

    private readonly IDocumentCatalog _catalog;
    private readonly ILogger<DocumentPageSelector> _logger;

    /// <summary>
    /// Creates a selector for documents in the supplied catalog.
    /// </summary>
    /// <param name="catalog">The source of document page counts.</param>
    public DocumentPageSelector(IDocumentCatalog catalog)
        : this(catalog, NullLogger<DocumentPageSelector>.Instance)
    {
    }

    /// <summary>
    /// Creates a selector that records the catalog count used to validate each selection.
    /// </summary>
    /// <param name="catalog">The source of document page counts.</param>
    /// <param name="logger">The destination for selection diagnostics.</param>
    public DocumentPageSelector(IDocumentCatalog catalog, ILogger<DocumentPageSelector> logger)
    {
        ArgumentNullException.ThrowIfNull(catalog);
        ArgumentNullException.ThrowIfNull(logger);
        _catalog = catalog;
        _logger = logger;
    }

    /// <summary>
    /// Looks up the document and validates the selection against its page count.
    /// </summary>
    /// <param name="documentId">The document to look up in the catalog.</param>
    /// <param name="expression">Page numbers and inclusive ranges accepted by <see cref="PageRange.Parse"/>.</param>
    /// <param name="cancellationToken">Cancels the catalog request.</param>
    /// <returns>The selected pages, in ascending order, with duplicates removed.</returns>
    /// <exception cref="DocumentCatalogException">The catalog lookup failed.</exception>
    /// <exception cref="OperationCanceledException">The caller canceled the request.</exception>
    /// <exception cref="FormatException">The page selection is malformed.</exception>
    /// <exception cref="ArgumentOutOfRangeException">A selected page falls outside the document.</exception>
    public async Task<IEnumerable<int>> SelectAsync(string documentId, string expression, CancellationToken cancellationToken)
    {
        ValidateRequest(documentId, expression);
        var pageCount = await _catalog.GetPageCountAsync(documentId, cancellationToken).ConfigureAwait(false);
        LogPageCount(_logger, pageCount);
        return PageRange.Parse(expression, pageCount);
    }

    /// <summary>
    /// Records the bound used for range validation without logging user input.
    /// </summary>
    /// <param name="logger">The selection logger.</param>
    /// <param name="pageCount">The page count returned by the catalog.</param>
    [LoggerMessage(PageCountEventId, LogLevel.Debug, "Validating selection against {PageCount} pages")]
    private static partial void LogPageCount(ILogger logger, int pageCount);

    /// <summary>
    /// Checks that the request identifies a document and supplies a selection.
    /// </summary>
    /// <param name="documentId">The identifier of the document to look up.</param>
    /// <param name="expression">The page selection to validate.</param>
    /// <exception cref="ArgumentException">The document identifier is null, empty, or whitespace.</exception>
    /// <exception cref="ArgumentNullException">The page selection is null.</exception>
    private static void ValidateRequest(string documentId, string expression)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(documentId);
        ArgumentNullException.ThrowIfNull(expression);
    }
}
