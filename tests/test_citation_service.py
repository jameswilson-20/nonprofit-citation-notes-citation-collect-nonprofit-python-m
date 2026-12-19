from src.citation_service import Citation, citation_key, dedupe_citations


def test_duplicate_search_results_share_one_archive_record():
    first = Citation("Annual Report", "https://example.org/report", "income")
    duplicate = Citation("Annual  Report", "https://example.org/report", "a newer excerpt")
    unique = Citation("Volunteer Guide", "https://example.org/guide", "reminders")

    result = dedupe_citations([first, duplicate, unique])

    assert result == [first, unique]
    assert citation_key(first) == citation_key(duplicate)
