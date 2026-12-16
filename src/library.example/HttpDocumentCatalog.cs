using Library.Example.Abstractions;
using Microsoft.Extensions.Http.Resilience;
using Microsoft.Extensions.Logging;
using Polly;
using System.Net;
using System.Text.Json;

namespace Library.Example;

/// <summary>
/// Reads document page counts from JSON metadata over HTTP.
/// </summary>
/// <param name="client">The HTTP client configured with the catalog directory.</param>
/// <param name="logger">The destination for catalog diagnostics.</param>
internal sealed partial class HttpDocumentCatalog(HttpClient client, ILogger<HttpDocumentCatalog> logger) : IDocumentCatalog
{
    private const int CatalogResponseEventId = 1002;

    private readonly HttpClient _client = client;
    private readonly ILogger<HttpDocumentCatalog> _logger = logger;

    /// <inheritdoc/>
    public async Task<int> GetPageCountAsync(string documentId, CancellationToken cancellationToken)
    {
        var path = GetDocumentPath(documentId);
        try
        {
            using var response = await _client.GetAsync(path, cancellationToken).ConfigureAwait(false);
            cancellationToken.ThrowIfCancellationRequested();
            LogCatalogResponse(_logger, response.StatusCode);
            EnsureSuccess(response);
            var json = await response.Content.ReadAsByteArrayAsync(cancellationToken).ConfigureAwait(false);
            return ReadPageCount(json);
        }
        catch (JsonException ex)
        {
            throw new DocumentCatalogException(DocumentCatalogFailure.InvalidResponse, "The catalog returned invalid JSON.", ex);
        }
        catch (HttpRequestException ex)
        {
            var failure = ClassifyTransportError(ex);
            throw new DocumentCatalogException(failure, "The catalog request failed.", ex);
        }
        catch (ExecutionRejectedException ex)
        {
            throw new DocumentCatalogException(DocumentCatalogFailure.Unavailable, "The catalog is temporarily unavailable.", ex);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            throw new DocumentCatalogException(DocumentCatalogFailure.Unavailable, "The catalog request timed out.", ex);
        }
    }

    /// <summary>
    /// Records the final HTTP status after the resilience policy has run.
    /// </summary>
    /// <param name="logger">The catalog logger.</param>
    /// <param name="statusCode">The HTTP response status.</param>
    [LoggerMessage(CatalogResponseEventId, LogLevel.Debug, "Catalog returned HTTP {StatusCode:D}")]
    private static partial void LogCatalogResponse(ILogger logger, HttpStatusCode statusCode);

    /// <summary>
    /// Maps an HTTP transport error to a catalog failure classification.
    /// </summary>
    /// <param name="exception">The failed HTTP request.</param>
    /// <returns>The catalog failure corresponding to the transport error.</returns>
    internal static DocumentCatalogFailure ClassifyTransportError(HttpRequestException exception)
    {
        var error = exception.HttpRequestError;
        if (error is HttpRequestError.NameResolutionError or HttpRequestError.ConnectionError or HttpRequestError.ResponseEnded)
        {
            return DocumentCatalogFailure.Unavailable;
        }

        return error is HttpRequestError.InvalidResponse or HttpRequestError.ConfigurationLimitExceeded
            ? DocumentCatalogFailure.InvalidResponse
            : DocumentCatalogFailure.Rejected;
    }

    /// <summary>
    /// Validates a document identifier and constructs its relative metadata path.
    /// </summary>
    /// <param name="documentId">The catalog identifier used as the metadata filename.</param>
    /// <returns>The relative path to the document's JSON metadata.</returns>
    /// <exception cref="ArgumentException">The identifier is empty, whitespace, or contains unsupported characters.</exception>
    /// <exception cref="ArgumentNullException">The identifier is null.</exception>
    private static Uri GetDocumentPath(string documentId)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(documentId);
        if (!documentId.All(static c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_'))
        {
            throw new ArgumentException("Use letters, digits, hyphens, or underscores for the document ID.", nameof(documentId));
        }

        return new Uri(documentId + ".json", UriKind.Relative);
    }

    /// <summary>
    /// Rejects unsuccessful HTTP responses with a classified catalog failure.
    /// </summary>
    /// <param name="response">The response returned by the catalog.</param>
    /// <exception cref="DocumentCatalogException">The response reports an unsuccessful status.</exception>
    private static void EnsureSuccess(HttpResponseMessage response)
    {
        if (response.IsSuccessStatusCode)
        {
            return;
        }

        if (response.StatusCode is HttpStatusCode.NotFound)
        {
            throw new DocumentCatalogException(DocumentCatalogFailure.NotFound, "The document was not found.");
        }

        var outcome = Outcome.FromResult(response);
        var failure = HttpClientResiliencePredicates.IsTransient(outcome) ? DocumentCatalogFailure.Unavailable : DocumentCatalogFailure.Rejected;
        throw new DocumentCatalogException(failure, $"The catalog returned HTTP {response.StatusCode:D}.");
    }

    /// <summary>
    /// Reads and validates the page count from document metadata.
    /// </summary>
    /// <param name="json">The UTF-8 encoded metadata response.</param>
    /// <returns>The positive page count in the metadata.</returns>
    /// <exception cref="JsonException">The metadata is not valid JSON.</exception>
    /// <exception cref="DocumentCatalogException">The metadata does not contain a positive page count.</exception>
    private static int ReadPageCount(byte[] json)
    {
        using var document = JsonDocument.Parse(json);
        var root = document.RootElement;
        var count = root.ValueKind is JsonValueKind.Object && root.TryGetProperty("pageCount", out var property) ? property : default;
        if (count.ValueKind is JsonValueKind.Number && count.TryGetInt32(out var pageCount) && pageCount > 0)
        {
            return pageCount;
        }

        throw new DocumentCatalogException(DocumentCatalogFailure.InvalidResponse, "Catalog metadata must contain a positive integer pageCount.");
    }
}
