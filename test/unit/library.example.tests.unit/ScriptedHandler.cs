using Microsoft.Extensions.DependencyInjection;
using System.Net;
using System.Net.Http.Headers;
using System.Text;

namespace Library.Example.Tests.Unit;

/// <summary>
/// Supplies scripted HTTP responses and records catalog requests.
/// </summary>
/// <param name="respond">Creates a response for each one-based request attempt.</param>
internal sealed class ScriptedHandler(Func<int, HttpResponseMessage> respond) : HttpMessageHandler
{
    private readonly Func<int, HttpResponseMessage> _respond = respond;

    /// <summary>
    /// The base directory used by the test catalog.
    /// </summary>
    internal static readonly Uri ScenarioDirectory = new("https://catalog.example/scenarios/eight-pages/");

    /// <summary>
    /// Gets the number of requests sent through the handler.
    /// </summary>
    internal int Attempts { get; private set; }

    /// <summary>
    /// Gets the most recent request URI.
    /// </summary>
    internal Uri? RequestUri { get; private set; }

    /// <summary>
    /// Gets the most recent request method.
    /// </summary>
    internal HttpMethod? Method { get; private set; }

    /// <summary>
    /// Creates services configured to send catalog requests through this handler.
    /// </summary>
    /// <returns>The service provider containing the catalog.</returns>
    internal ServiceProvider Compose()
    {
        var services = new ServiceCollection();
        services.AddLogging(TestTelemetry.ConfigureLogging);
        services.AddDocumentPageSelection(ScenarioDirectory).ConfigurePrimaryHttpMessageHandler(() => this);
        return services.BuildServiceProvider();
    }

    /// <summary>
    /// Creates a successful JSON response.
    /// </summary>
    /// <param name="json">The response body.</param>
    /// <returns>The HTTP response containing the supplied JSON.</returns>
    internal static HttpResponseMessage JsonResponse(string json)
    {
        return new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json"),
        };
    }

    /// <summary>
    /// Creates an HTTP response with a retry delay.
    /// </summary>
    /// <param name="statusCode">The status returned to the catalog client.</param>
    /// <param name="retryAfter">The retry delay, or zero when omitted.</param>
    /// <returns>The response with a retry-after header.</returns>
    internal static HttpResponseMessage RetryableResponse(HttpStatusCode statusCode, TimeSpan? retryAfter = null)
    {
        return new HttpResponseMessage(statusCode)
        {
            Headers = { RetryAfter = new RetryConditionHeaderValue(retryAfter ?? TimeSpan.Zero) },
        };
    }

    /// <inheritdoc/>
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        RequestUri = request.RequestUri;
        Method = request.Method;
        Attempts++;
        return Task.FromResult(_respond(Attempts));
    }
}
