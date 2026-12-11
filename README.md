# Vendor List Update Checker

A small Python project that compares two fictional screening-list files and decides
whether today's vendor update is safe to release.

## What it does

1. Loads `list_yesterday.csv` and `list_today.csv`.
2. Compares records by `id`: added, removed, and changed.
3. Runs quality checks and classifies issues as **CRITICAL** or **WARNING**.
4. Produces a **HOLD** or **RELEASE** decision with written reasons.
5. Writes an Excel report with `Summary`, `Changes`, and `Issues` sheets.
6. Produces a vendor email draft when the decision is HOLD.

## Files

```text
checker.py              main logic: load, compare, check, decide, report, email
explore.py              optional step-by-step inspection of the two CSV files
list_yesterday.csv      baseline vendor list (fictional data)
list_today.csv          today's vendor update (contains deliberate errors)
vendor_list_report.xlsx generated Excel report
vendor_email.txt        generated email draft (only when the decision is HOLD)
requirements.txt        Python dependencies
tests/test_checks.py    pytest tests for the checks and decision
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python3 checker.py
```

## Output

- `vendor_list_report.xlsx`
  - **Summary**: row counts, change counts, removal rate, issue counts, decision, reasons
  - **Changes**: added and removed records; one row per changed field
  - **Issues**: every CRITICAL and WARNING issue with id, field, issue, and value
- `vendor_email.txt`: a draft listing the affected ids and problems, generated only
  when the decision is HOLD.

## Rules

CRITICAL (any one produces HOLD):

- missing name
- duplicate id
- `list_type` other than `SANCTIONS` or `PEP`
- birth date in the future

WARNING (does not block release):

- missing birth date
- invalid country code
- non-empty birth date that is not in `YYYY-MM-DD` format

Release decision:

- **HOLD** if there is any CRITICAL issue **or** more than 2% of yesterday's records
  were removed.
- **RELEASE** only when there are no CRITICAL issues **and** removals are 2% or less.

Duplicate ids are excluded from the added/removed/changed comparison. They are still
reported as a CRITICAL issue, and today's release is consequently HOLD.

## Tests

```bash
python3 -m pytest
```

Expected result: all tests pass.

## Limitations

- The data is fictional and is not checked against real sanctions, PEP, or adverse
  media sources.
- The country list uses official ISO 3166-1 alpha-2 codes. User-assigned codes such
  as `XK` (Kosovo) are flagged and would need a documented policy exception.
- Birth dates must use `YYYY-MM-DD`. Other formats are reported as warnings rather
  than parsed, to avoid guessing a date incorrectly.
- Duplicate ids are deliberately excluded from the change comparison, so modifications
  to those records do not appear in the `Changes` sheet. They appear in `Issues`.
- The removal rate uses yesterday's row count as the denominator. If yesterday's file
  itself contained duplicates, the rate could be understated; such duplicates are a
  separate data-quality concern.
- The 2% threshold is an internal policy rule for this exercise, not a regulatory
  requirement.
- The checker does not do fuzzy name matching, age plausibility checks, or screening
  against external lists.
- There is no database, user authentication, or persistent audit log. The CSV and
  Excel files are the record.
- `vendor_email.txt` is a draft only. It is never sent automatically, contains personal
  data, and must be sent through the bank's approved secure channel.
- "Today" for the future-date check uses the local date. A CI runner may use UTC, so
  the date can differ by a few hours from the bank's local date.
- The checker assumes the expected columns are present. Missing or extra columns are
  not yet validated explicitly.
- Whitespace is trimmed for comparison, but letter case is not normalised. A case-only
  change is reported as a change.
