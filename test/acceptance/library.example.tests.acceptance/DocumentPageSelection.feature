Feature: Document page selection
  Readers can select individual pages and inclusive ranges from a cataloged document.

  Scenario: Overlapping ranges return each page once in ascending order
    Given the catalog lists "handbook" as having 8 pages
    When I select "8, 3-5, 4" from "handbook"
    Then the selected pages are
      | Page |
      | 3    |
      | 4    |
      | 5    |
      | 8    |

  Scenario: A range extending beyond the document is rejected
    Given the catalog lists "handbook" as having 7 pages
    When I select "6-8" from "handbook"
    Then the selection is rejected as out of range
