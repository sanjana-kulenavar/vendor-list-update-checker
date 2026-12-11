"""Tests for the quality checks and release decision."""

import pandas as pd

from checker import (
    build_changes_table,
    compare_lists,
    make_release_decision,
    run_quality_checks,
)

COLUMNS = ["id", "name", "list_type", "dob", "country"]
AS_OF = pd.Timestamp("2026-12-11")


def make_list(rows):
    """Build a small list DataFrame with the expected columns."""
    return pd.DataFrame(rows, columns=COLUMNS)


def make_issues(rows):
    """Build a small issues DataFrame with the expected columns."""
    return pd.DataFrame(
        rows, columns=["severity", "id", "name", "field", "issue", "value"]
    )


def issue_names(issues):
    return issues["issue"].tolist()


def test_missing_name_is_critical():
    today = make_list([["V1", "", "SANCTIONS", "1980-01-01", "FR"]])

    issues = run_quality_checks(today, AS_OF)

    assert "Missing name" in issue_names(issues)
    row = issues[issues["issue"] == "Missing name"].iloc[0]
    assert row["severity"] == "CRITICAL"


def test_duplicate_id_is_reported_once():
    today = make_list(
        [
            ["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"],
            ["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"],
        ]
    )

    issues = run_quality_checks(today, AS_OF)
    duplicate_issues = issues[issues["issue"].str.startswith("Duplicate id")]

    assert len(duplicate_issues) == 1
    assert duplicate_issues.iloc[0]["severity"] == "CRITICAL"
    assert "2 occurrences" in duplicate_issues.iloc[0]["issue"]


def test_invalid_list_type_is_critical():
    today = make_list([["V1", "Alice", "SANCTION", "1980-01-01", "FR"]])

    issues = run_quality_checks(today, AS_OF)

    assert "Invalid list_type" in issue_names(issues)
    row = issues[issues["issue"] == "Invalid list_type"].iloc[0]
    assert row["severity"] == "CRITICAL"


def test_future_birth_date_is_critical():
    today = make_list([["V1", "Alice", "SANCTIONS", "2031-05-01", "FR"]])

    issues = run_quality_checks(today, AS_OF)

    assert "Birth date in the future" in issue_names(issues)
    row = issues[issues["issue"] == "Birth date in the future"].iloc[0]
    assert row["severity"] == "CRITICAL"


def test_missing_birth_date_is_warning():
    today = make_list([["V1", "Alice", "SANCTIONS", "", "FR"]])

    issues = run_quality_checks(today, AS_OF)

    assert "Missing birth date" in issue_names(issues)
    row = issues[issues["issue"] == "Missing birth date"].iloc[0]
    assert row["severity"] == "WARNING"


def test_invalid_country_is_warning():
    today = make_list([["V1", "Alice", "SANCTIONS", "1980-01-01", "XX"]])

    issues = run_quality_checks(today, AS_OF)

    assert "Invalid country code" in issue_names(issues)
    row = issues[issues["issue"] == "Invalid country code"].iloc[0]
    assert row["severity"] == "WARNING"


def test_namibia_country_code_is_valid():
    today = make_list([["V1", "Alice", "SANCTIONS", "1980-01-01", "NA"]])

    issues = run_quality_checks(today, AS_OF)

    assert issues.empty


def test_duplicate_ids_are_excluded_from_comparison():
    yesterday = make_list(
        [
            ["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"],
            ["V2", "Bob", "PEP", "1980-01-01", "FR"],
        ]
    )
    today = make_list(
        [
            ["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"],
            ["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"],
            ["V2", "Bobby", "PEP", "1980-01-01", "FR"],
        ]
    )

    result = compare_lists(yesterday, today)

    assert result["blocked_ids"] == ["V1"]
    assert result["added"].empty
    assert result["removed"].empty
    assert result["changed"]["id"].tolist() == ["V2"]


def test_hold_on_critical_issue():
    yesterday = make_list([["V1", "Alice", "SANCTIONS", "1980-01-01", "FR"]])
    issues = make_issues(
        [["CRITICAL", "V1", "Alice", "name", "Missing name", ""]]
    )
    result = {"removed": make_list([])}

    decision = make_release_decision(yesterday, result, issues)

    assert decision["decision"] == "HOLD"


def test_hold_when_removals_are_above_two_percent():
    yesterday = make_list(
        [[f"V{i}", "Alice", "SANCTIONS", "1980-01-01", "FR"] for i in range(100)]
    )
    removed = make_list(
        [[f"V{i}", "Alice", "SANCTIONS", "1980-01-01", "FR"] for i in range(3)]
    )

    decision = make_release_decision(yesterday, {"removed": removed}, make_issues([]))

    assert decision["removal_rate"] == 3.0
    assert decision["decision"] == "HOLD"


def test_release_at_exactly_two_percent():
    yesterday = make_list(
        [[f"V{i}", "Alice", "SANCTIONS", "1980-01-01", "FR"] for i in range(100)]
    )
    removed = make_list(
        [[f"V{i}", "Alice", "SANCTIONS", "1980-01-01", "FR"] for i in range(2)]
    )

    decision = make_release_decision(yesterday, {"removed": removed}, make_issues([]))

    assert decision["removal_rate"] == 2.0
    assert decision["decision"] == "RELEASE"


def test_two_changed_fields_make_two_change_rows():
    result = {
        "added": make_list([]),
        "removed": make_list([]),
        "changed": pd.DataFrame(
            [
                {
                    "id": "V1",
                    "field": "dob",
                    "old_value": "1970-01-01",
                    "new_value": "1971-01-01",
                },
                {
                    "id": "V1",
                    "field": "country",
                    "old_value": "FR",
                    "new_value": "DE",
                },
            ]
        ),
    }
    today = make_list([["V1", "Alice", "SANCTIONS", "1971-01-01", "DE"]])

    changes = build_changes_table(result, today)

    assert len(changes) == 2
    assert set(changes["field"]) == {"dob", "country"}
