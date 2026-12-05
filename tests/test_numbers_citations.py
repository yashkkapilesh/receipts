from prd_receipts.citations import find_citations
from prd_receipts.numbers import claim_numbers, find_missing


def raws(text):
    return [n.raw for n in claim_numbers(text)]


def test_claim_numbers_skip_ids_years_durations_and_dates():
    text = ("In 2026, SUP-1042 and Q3 show 30-day retention of 22% for 7 of 12 teams "
            "on October 14 with 1,240 tickets and 3x growth")
    assert raws(text) == ["22%", "1,240", "3x"]


def test_percent_matching_with_rounding_and_structured_decimals():
    nums = claim_numbers("Retention is 22%")
    assert find_missing(nums, "d30 retention was 21.6% last quarter") == []
    assert find_missing(nums, "retention 0.22", structured=True) == []
    assert find_missing(nums, "retention 0.22") != []  # prose needs the % sign
    assert find_missing(nums, "retention was 18%") == nums


def test_approximate_and_suffixed_numbers():
    nums = claim_numbers("about 1.2k tickets")
    assert find_missing(nums, "1,187 tickets") == []


def test_citations_detected():
    raw = ("Churn rose (SUP-1042) per interview #3 and research/metrics.csv:4, see "
           "[deck](https://example.com/deck) (source: Q3 board pack)[^2]")
    cits = find_citations(raw, {"2": "Support export, INT-07"})
    kinds = {(c.kind, c.value) for c in cits}
    assert ("ticket", "SUP-1042") in kinds
    assert ("interview", "3") in kinds
    assert ("file", "research/metrics.csv:4") in kinds
    assert ("url", "https://example.com/deck") in kinds
    assert ("source", "Q3 board pack") in kinds
    assert ("footnote", "2") in kinds
    assert ("ticket", "INT-07") in kinds  # nested inside the footnote


def test_ticket_stoplist():
    assert find_citations("COVID-19 changed how users work") == []
