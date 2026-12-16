using Microsoft.Extensions.Logging;
using Microsoft.Testing.Extensions;
using Microsoft.Testing.Platform.Builder;
using OpenTelemetry.Logs;
using OpenTelemetry.Resources;

namespace Library.Example.Tests;

/// <summary>
/// Connects MTP execution telemetry and per-test application logging to the test runner.
/// </summary>
internal static class TestTelemetry
{
    /// <summary>
    /// Lets MTP own the trace and metric providers for the lifetime of the test executable.
    /// </summary>
    /// <param name="builder">The MTP builder created by xUnit.</param>
    /// <param name="_">The command line required by the generated extension hook.</param>
    internal static void AddExtensions(ITestApplicationBuilder builder, string[] _) =>
        builder.AddOpenTelemetryProviderFromEnvironment();

    /// <summary>
    /// Routes application logs to the current test's TRX output and optionally to OTLP.
    /// </summary>
    /// <param name="builder">The logging builder scoped to this test.</param>
    /// <exception cref="InvalidOperationException">No xUnit test is running.</exception>
    internal static void ConfigureLogging(ILoggingBuilder builder)
    {
        var context = TestContext.Current;
        if (context.Test is not { } test || context.TestOutputHelper is not { } output)
        {
            throw new InvalidOperationException("Configure logging inside an xUnit test.");
        }

        builder.AddXUnit(output);
        builder.AddFilter("Library.Example", LogLevel.Debug);

        if (!ExportLogs())
        {
            return;
        }

        builder.AddOpenTelemetry(options =>
        {
            options.SetResourceBuilder(ResourceBuilder.CreateDefault().AddTestingPlatformResource()
                .AddAttributes(new Dictionary<string, object>(StringComparer.Ordinal)
                {
                    ["test.case.name"] = test.TestDisplayName,
                    ["xunit.test.id"] = test.UniqueID,
                }));
            // A short test can flush its first batch during disposal, when the test's
            // service provider can no longer resolve IHttpClientFactory.
            options.AddOtlpExporter(static exporter => exporter.HttpClientFactory = static () => new HttpClient());
        });
    }

    /// <summary>
    /// Follows MTP's opt-in exporter policy for the separate application log signal.
    /// </summary>
    /// <returns>Whether the test environment requested OTLP logs.</returns>
    private static bool ExportLogs()
    {
        if (string.Equals(Environment.GetEnvironmentVariable("OTEL_SDK_DISABLED"), "true", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        var exporter = Environment.GetEnvironmentVariable("OTEL_LOGS_EXPORTER");
        return string.IsNullOrWhiteSpace(exporter)
            ? !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("OTEL_EXPORTER_OTLP_ENDPOINT"))
            : string.Equals(exporter, "otlp", StringComparison.OrdinalIgnoreCase);
    }
}
