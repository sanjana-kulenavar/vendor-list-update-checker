# Vendor List Update Checker

A controlled, repeatable process for reviewing vendor screening-list updates before
release. The checker compares a baseline list with the vendor's current file, identifies
additions, removals and field-level changes, applies data-quality controls, and produces
an auditable **HOLD / RELEASE** decision supported by an Excel evidence pack and a
vendor query draft.

The project is intended as a reference implementation for sanctions, PEP, and adverse
media list maintenance, where release decisions must be explainable and reproducible.

## Workflow

1. Load `list_yesterday.csv` and `list_today.csv` as literal text, preserving identifiers
   and country codes.
2. Compare records by `id` and classify additions, removals, and changes.
3. Exclude duplicated ids from the change comparison and report them separately.
4. Apply CRITICAL and WARNING data-quality rules.
5. Produce a HOLD or RELEASE decision with written reasons.
6. Generate an Excel report containing `Summary`, `Changes`, and `Issues`.
7. Generate a vendor email draft when the update is placed on hold.

## Repository contents

```text
checker.py              Core workflow: load, compare, validate, decide, report, notify
explore.py              Optional data-profiling utility for the two input files
list_yesterday.csv      Baseline vendor list (fictional data)
list_today.csv          Current vendor update (contains deliberate defects)
vendor_list_report.xlsx Generated Excel evidence pack
vendor_email.txt        Generated vendor query draft (HOLD only)
requirements.txt        Runtime and test dependencies
tests/test_checks.py    Automated tests for controls and decision boundaries
.github/workflows/check.yml  CI workflow: tests, daily check, artifact upload
```

Generated outputs are intentionally excluded from version control. They are recreated
on each run and are handled as pipeline artifacts rather than source files.

## Requirements and setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python3 checker.py
```

The command prints the comparison, quality findings, release decision and reasons, then
writes the report and, when applicable, the vendor email draft. A HOLD decision exits
with status `1`; a RELEASE exits with status `0`.

Optional data profiling:

```bash
python3 explore.py
```

## Release controls

### CRITICAL findings

Any CRITICAL finding produces a HOLD:

- missing name
- duplicate id
- `list_type` other than `SANCTIONS` or `PEP`
- birth date in the future

### WARNING findings

Warnings are recorded but do not block release:

- missing birth date
- invalid country code
- non-empty birth date that is not in `YYYY-MM-DD` format

### Decision rule

- **HOLD** if any CRITICAL finding exists **or** more than 2% of yesterday's records
  were removed.
- **RELEASE** only when no CRITICAL finding exists **and** removals are 2% or less.

The decision is always accompanied by explicit reasons. The 2% threshold is an internal
release control, not a regulatory requirement.

### Duplicate handling

An id that occurs more than once is treated as an identity ambiguity. Duplicated ids are
excluded from the added, removed, and changed comparison, reported as a CRITICAL finding,
and raised with the vendor. This prevents a duplicate from creating false change counts.

## Outputs

### Excel evidence pack

- **Summary** — record counts, change counts, removal rate, issue counts, decision, and
  reasons.
- **Changes** — added and removed records, plus one row per changed field with the old
  and new values.
- **Issues** — every CRITICAL and WARNING finding with record id, field, finding, and
  offending value.

### Vendor email draft

Generated only when the decision is HOLD. It lists affected record ids, critical findings,
warnings, and removals requiring confirmation. The draft is not sent automatically and
must be transmitted through the bank's approved secure channel.

## Automation

The workflow in `.github/workflows/check.yml` runs:

- on every push
- once a day at 06:00 UTC
- manually from the Actions tab using `workflow_dispatch`

Each run installs dependencies, executes the test suite, runs the checker, and uploads
`vendor_list_report.xlsx` as a downloadable artifact. The artifact upload uses
`if: always()`, so the report is retained even when the checker fails. A HOLD decision
returns exit status `1`, making the run fail visibly after the report has been written.

## Tests

```bash
python3 -m pytest -q
```

The suite covers each critical and warning rule, the `NA` country-code case, duplicate
exclusion, HOLD and RELEASE paths, the exact 2% decision boundary, and field-level change
reporting.

## Design decisions

- **Identifiers are read as text.** This preserves leading zeros and prevents pandas from
  converting ids into numbers.
- **Unknown values are not inferred.** `keep_default_na=False` preserves literal values
  such as `NA` (Namibia) instead of treating them as missing.
- **Missingness is defined explicitly.** Only blank or whitespace-only cells count as
  missing.
- **Dates use a strict format.** Birth dates must be `YYYY-MM-DD`; ambiguous formats are
  reported rather than guessed.
- **Vendor data is not silently modified.** Whitespace is trimmed for comparison, but raw
  values are retained in the report and case changes remain visible.
- **Generated evidence is not committed.** Reports and vendor drafts are ignored and
  produced as pipeline artifacts.

## Limitations and assumptions

- The dataset is fictional and is not validated against live sanctions, PEP, or adverse
  media sources.
- Country validation uses official ISO 3166-1 alpha-2 codes. User-assigned codes such as
  `XK` (Kosovo) require a documented policy exception.
- Birth dates outside `YYYY-MM-DD` are reported as warnings rather than parsed.
- Duplicated ids are excluded from the change comparison, so modifications to those
  records appear only in the Issues sheet.
- The removal rate uses yesterday's row count as the denominator. Duplicates in the
  baseline could understate the rate; they are a separate data-quality concern.
- The checker does not perform fuzzy name matching, age plausibility checks, or screening
  against external lists.
- There is no database, authentication layer, or persistent audit log. The CSV inputs and
  generated Excel report constitute the operational record.
- The checker assumes the expected columns are present. Missing or additional columns are
  not yet validated explicitly.
- The future-date control uses the local date. A CI runner may use UTC, which can differ
  from the bank's local date by a few hours.
- The vendor email contains personal data and is a draft only.
