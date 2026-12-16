using AwesomeAssertions;
using Library.Example.Abstractions;
using Microsoft.Extensions.Logging;
using NSubstitute;

namespace Library.Example.Tests.Unit;

/// <summary>
/// Exercises selection against the page count reported by the catalog.
/// </summary>
public class DocumentPageSelectorTests
{
    /// <summary>
    /// Checks that a requested page within the catalog count is selected.
    /// </summary>
    /// <returns>A task representing the asynchronous test.</returns>
    [Fact]
    public async Task SelectAsync_WhenTheCatalogReportsEightPages_ThenSelectsPageEight()
    {
        // Arrange
        var token = TestContext.Current.CancellationToken;
        var catalog = Substitute.For<IDocumentCatalog>();
        catalog.GetPageCountAsync("manual", token).Returns(8);
        using var logging = LoggerFactory.Create(TestTelemetry.ConfigureLogging);
        var selector = new DocumentPageSelector(catalog, logging.CreateLogger<DocumentPageSelector>());

        // Act
        var pages = await selector.SelectAsync("manual", "8", token);

        // Assert
        pages.Should().Equal([8], "the requested page exists in the catalog's edition of the manual");
    }

    /// <summary>
    /// Checks that a requested page beyond the catalog count is rejected.
    /// </summary>
    /// <returns>A task representing the asynchronous test.</returns>
    [Fact]
    public async Task SelectAsync_WhenTheCatalogReportsSevenPages_ThenRejectsPageEight()
    {
        // Arrange
        var token = TestContext.Current.CancellationToken;
        var catalog = Substitute.For<IDocumentCatalog>();
        catalog.GetPageCountAsync("manual", token).Returns(7);
        using var logging = LoggerFactory.Create(TestTelemetry.ConfigureLogging);
        var selector = new DocumentPageSelector(catalog, logging.CreateLogger<DocumentPageSelector>());

        // Act
        var act = async () => await selector.SelectAsync("manual", "8", token);

        // Assert
        await act.Should().ThrowAsync<ArgumentOutOfRangeException>("the requested page is past the end of this edition of the manual");
    }
}
