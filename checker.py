"""Vendor List Update Checker - comparison stage."""

import sys
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font

BASE_DIR = Path(__file__).parent
YESTERDAY_FILE = BASE_DIR / "list_yesterday.csv"
TODAY_FILE = BASE_DIR / "list_today.csv"
REPORT_FILE = BASE_DIR / "vendor_list_report.xlsx"
EMAIL_FILE = BASE_DIR / "vendor_email.txt"

FIELDS = ["name", "list_type", "dob", "country"]

# ISO 3166-1 alpha-2 country codes.
VALID_COUNTRIES = {
    "AD", "AE", "AF", "AG", "AI", "AL", "AM", "AO", "AQ", "AR", "AS", "AT",
    "AU", "AW", "AX", "AZ", "BA", "BB", "BD", "BE", "BF", "BG", "BH", "BI",
    "BJ", "BL", "BM", "BN", "BO", "BQ", "BR", "BS", "BT", "BV", "BW", "BY",
    "BZ", "CA", "CC", "CD", "CF", "CG", "CH", "CI", "CK", "CL", "CM", "CN",
    "CO", "CR", "CU", "CV", "CW", "CX", "CY", "CZ", "DE", "DJ", "DK", "DM",
    "DO", "DZ", "EC", "EE", "EG", "EH", "ER", "ES", "ET", "FI", "FJ", "FK",
    "FM", "FO", "FR", "GA", "GB", "GD", "GE", "GF", "GG", "GH", "GI", "GL",
    "GM", "GN", "GP", "GQ", "GR", "GS", "GT", "GU", "GW", "GY", "HK", "HM",
    "HN", "HR", "HT", "HU", "ID", "IE", "IL", "IM", "IN", "IO", "IQ", "IR",
    "IS", "IT", "JE", "JM", "JO", "JP", "KE", "KG", "KH", "KI", "KM", "KN",
    "KP", "KR", "KW", "KY", "KZ", "LA", "LB", "LC", "LI", "LK", "LR", "LS",
    "LT", "LU", "LV", "LY", "MA", "MC", "MD", "ME", "MF", "MG", "MH", "MK",
    "ML", "MM", "MN", "MO", "MP", "MQ", "MR", "MS", "MT", "MU", "MV", "MW",
    "MX", "MY", "MZ", "NA", "NC", "NE", "NF", "NG", "NI", "NL", "NO", "NP",
    "NR", "NU", "NZ", "OM", "PA", "PE", "PF", "PG", "PH", "PK", "PL", "PM",
    "PN", "PR", "PS", "PT", "PW", "PY", "QA", "RE", "RO", "RS", "RU", "RW",
    "SA", "SB", "SC", "SD", "SE", "SG", "SH", "SI", "SJ", "SK", "SL", "SM",
    "SN", "SO", "SR", "SS", "ST", "SV", "SX", "SY", "SZ", "TC", "TD", "TF",
    "TG", "TH", "TJ", "TK", "TL", "TM", "TN", "TO", "TR", "TT", "TV", "TW",
    "TZ", "UA", "UG", "UM", "US", "UY", "UZ", "VA", "VC", "VE", "VG", "VI",
    "VN", "VU", "WF", "WS", "YE", "YT", "ZA", "ZM", "ZW",
}

ISSUE_COLUMNS = ["severity", "id", "name", "field", "issue", "value"]


def load_list(path):
    """Read a screening list CSV as literal text, with no automatic NA conversion."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def missing_mask(series):
    """True where a cell is empty or contains only whitespace."""
    return series.str.strip().eq("")


def duplicate_rows(df, source):
    """Return every row whose id occurs more than once in this file."""
    rows = df[df["id"].duplicated(keep=False)].copy()
    rows.insert(0, "source", source)
    return rows


def compare_lists(yesterday, today):
    """Compare two lists and return added, removed, changed and duplicate rows."""
    duplicates = pd.concat(
        [
            duplicate_rows(yesterday, "yesterday"),
            duplicate_rows(today, "today"),
        ],
        ignore_index=True,
    )
    blocked_ids = set(duplicates["id"])

    y_clean = yesterday[~yesterday["id"].isin(blocked_ids)].copy()
    t_clean = today[~today["id"].isin(blocked_ids)].copy()

    yesterday_ids = set(y_clean["id"])
    today_ids = set(t_clean["id"])

    added_ids = today_ids - yesterday_ids
    removed_ids = yesterday_ids - today_ids
    common_ids = yesterday_ids & today_ids

    added = t_clean[t_clean["id"].isin(added_ids)].sort_values("id")
    removed = y_clean[y_clean["id"].isin(removed_ids)].sort_values("id")

    y_indexed = y_clean.set_index("id")
    t_indexed = t_clean.set_index("id")

    changed_records = []
    for record_id in sorted(common_ids):
        for field in FIELDS:
            old_raw = y_indexed.at[record_id, field]
            new_raw = t_indexed.at[record_id, field]
            if old_raw.strip() != new_raw.strip():
                changed_records.append(
                    {
                        "id": record_id,
                        "field": field,
                        "old_value": old_raw,
                        "new_value": new_raw,
                    }
                )

    changed = pd.DataFrame(
        changed_records, columns=["id", "field", "old_value", "new_value"]
    )

    return {
        "added": added.reset_index(drop=True),
        "removed": removed.reset_index(drop=True),
        "changed": changed,
        "duplicates": duplicates.reset_index(drop=True),
        "blocked_ids": sorted(blocked_ids),
    }


def print_comparison(result):
    """Print the comparison in a human-readable form."""
    print(f"\nAdded records: {len(result['added'])}")
    if not result["added"].empty:
        print(result["added"][["id"] + FIELDS].to_string(index=False))

    print(f"\nRemoved records: {len(result['removed'])}")
    if not result["removed"].empty:
        print(result["removed"][["id"] + FIELDS].to_string(index=False))

    print(f"\nChanged records: {result['changed']['id'].nunique()}")
    if not result["changed"].empty:
        print(result["changed"].to_string(index=False))

    print(f"\nDuplicate ids excluded from comparison: {result['blocked_ids']}")
    if not result["duplicates"].empty:
        print(result["duplicates"][["source", "id"] + FIELDS].to_string(index=False))


def run_quality_checks(df, as_of=None):
    """Check today's list and return one row per issue found."""
    if as_of is None:
        as_of = pd.Timestamp.today().normalize()

    df = df.reset_index(drop=True)
    issues = []

    def add(severity, row, field, issue, value):
        issues.append(
            {
                "severity": severity,
                "id": row["id"],
                "name": row["name"],
                "field": field,
                "issue": issue,
                "value": value,
            }
        )

    duplicate_ids = df.loc[df["id"].duplicated(keep=False), "id"].unique()
    for record_id in sorted(duplicate_ids):
        count = int((df["id"] == record_id).sum())
        first_name = df.loc[df["id"] == record_id, "name"].iloc[0]
        issues.append(
            {
                "severity": "CRITICAL",
                "id": record_id,
                "name": first_name,
                "field": "id",
                "issue": f"Duplicate id ({count} occurrences)",
                "value": record_id,
            }
        )

    parsed_dob = pd.to_datetime(df["dob"], format="%Y-%m-%d", errors="coerce")

    for position, row in df.iterrows():
        if row["name"].strip() == "":
            add("CRITICAL", row, "name", "Missing name", row["name"])

        if row["list_type"].strip() not in ("SANCTIONS", "PEP"):
            add("CRITICAL", row, "list_type", "Invalid list_type", row["list_type"])

        if row["dob"].strip() == "":
            add("WARNING", row, "dob", "Missing birth date", row["dob"])
        elif pd.isna(parsed_dob.loc[position]):
            add("WARNING", row, "dob", "Invalid birth date format", row["dob"])
        elif parsed_dob.loc[position] > as_of:
            add("CRITICAL", row, "dob", "Birth date in the future", row["dob"])

        if row["country"].strip() not in VALID_COUNTRIES:
            add("WARNING", row, "country", "Invalid country code", row["country"])

    issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS)

    if not issues_df.empty:
        order = {"CRITICAL": 0, "WARNING": 1}
        issues_df["_order"] = issues_df["severity"].map(order)
        issues_df = issues_df.sort_values(["_order", "id", "field"])
        issues_df = issues_df.drop(columns="_order").reset_index(drop=True)

    return issues_df


def print_issues(issues, as_of):
    """Print the quality-check results."""
    critical = (issues["severity"] == "CRITICAL").sum()
    warning = (issues["severity"] == "WARNING").sum()

    print(f"\nQuality checks as of {as_of.date()}")
    print(f"CRITICAL issues: {critical}")
    print(f"WARNING issues: {warning}")

    if issues.empty:
        print("No issues found.")
    else:
        print(issues.to_string(index=False))


def make_release_decision(yesterday, result, issues):
    """Apply the release rules and return the decision with its reasons."""
    total_yesterday = len(yesterday)
    removed_count = len(result["removed"])
    removal_rate = (removed_count / total_yesterday * 100) if total_yesterday else 0.0

    critical = issues[issues["severity"] == "CRITICAL"]
    warning_count = int((issues["severity"] == "WARNING").sum())

    reasons = []

    if critical.empty:
        reasons.append("No CRITICAL issues found.")
    else:
        for _, issue in critical.iterrows():
            value = str(issue["value"]).strip()
            suffix = f" [value: {value}]" if value and issue["field"] != "id" else ""
            reasons.append(
                f"CRITICAL {issue['id']}: {issue['issue']} "
                f"in '{issue['field']}'{suffix}"
            )

    if removal_rate > 2.0:
        reasons.append(
            f"Removed {removed_count} of {total_yesterday} records "
            f"({removal_rate:.2f}%), above the 2% limit."
        )
    else:
        reasons.append(
            f"Removed {removed_count} of {total_yesterday} records "
            f"({removal_rate:.2f}%), within the 2% limit."
        )

    hold = not critical.empty or removal_rate > 2.0

    return {
        "decision": "HOLD" if hold else "RELEASE",
        "reasons": reasons,
        "removed_count": removed_count,
        "total_yesterday": total_yesterday,
        "removal_rate": removal_rate,
        "critical_count": len(critical),
        "warning_count": warning_count,
    }


def print_decision(decision):
    """Print the release decision and every reason behind it."""
    print(f"\nRELEASE DECISION: {decision['decision']}")
    print("Reasons:")
    for reason in decision["reasons"]:
        print(f"  - {reason}")
    print(f"Warnings: {decision['warning_count']} (do not block release)")


def build_changes_table(result, today):
    """Build one readable table of added, removed and changed records."""
    columns = [
        "change_type", "id", "name", "list_type", "dob", "country",
        "field", "old_value", "new_value",
    ]
    rows = []

    for change_type, records in (
        ("ADDED", result["added"]),
        ("REMOVED", result["removed"]),
    ):
        for _, record in records.iterrows():
            rows.append(
                {
                    "change_type": change_type,
                    "id": record["id"],
                    "name": record["name"],
                    "list_type": record["list_type"],
                    "dob": record["dob"],
                    "country": record["country"],
                    "field": "",
                    "old_value": "",
                    "new_value": "",
                }
            )

    if not result["changed"].empty:
        today_lookup = today.drop_duplicates("id").set_index("id")
        for _, change in result["changed"].iterrows():
            record = today_lookup.loc[change["id"]]
            rows.append(
                {
                    "change_type": "CHANGED",
                    "id": change["id"],
                    "name": record["name"],
                    "list_type": record["list_type"],
                    "dob": record["dob"],
                    "country": record["country"],
                    "field": change["field"],
                    "old_value": change["old_value"],
                    "new_value": change["new_value"],
                }
            )

    return pd.DataFrame(rows, columns=columns)


def write_report(path, yesterday, today, result, issues, decision, as_of):
    """Write the Summary, Changes and Issues sheets to an Excel workbook."""
    changed_ids = (
        result["changed"]["id"].nunique() if not result["changed"].empty else 0
    )
    blocked_ids = ", ".join(result["blocked_ids"]) if result["blocked_ids"] else "None"

    summary_rows = [
        ("Report generated", pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("Quality checks as of", as_of.strftime("%Y-%m-%d")),
        ("Yesterday rows", len(yesterday)),
        ("Today rows", len(today)),
        ("Added records", len(result["added"])),
        ("Removed records", len(result["removed"])),
        ("Removal rate", f"{decision['removal_rate']:.2f}%"),
        ("Changed records", changed_ids),
        ("Critical issues", decision["critical_count"]),
        ("Warning issues", decision["warning_count"]),
        ("Duplicate ids excluded", blocked_ids),
        ("Decision", decision["decision"]),
    ]
    for number, reason in enumerate(decision["reasons"], start=1):
        summary_rows.append((f"Reason {number}", reason))

    summary_df = pd.DataFrame(summary_rows, columns=["Item", "Value"])
    changes_df = build_changes_table(result, today)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        changes_df.to_excel(writer, sheet_name="Changes", index=False)
        issues.to_excel(writer, sheet_name="Issues", index=False)

        for sheet_name in ("Summary", "Changes", "Issues"):
            sheet = writer.sheets[sheet_name]
            sheet.freeze_panes = "A2"

            for cell in sheet[1]:
                cell.font = Font(bold=True)

            for column_cells in sheet.columns:
                longest = max(
                    (len(str(cell.value)) if cell.value is not None else 0)
                    for cell in column_cells
                )
                width = min(max(longest + 2, 12), 60)
                sheet.column_dimensions[column_cells[0].column_letter].width = width

    return path


def format_email_issue(issue):
    """Turn one issue row into a short, readable sentence for the vendor."""
    record_id = issue["id"]
    value = str(issue["value"]).strip()
    text = issue["issue"]

    if issue["field"] == "id":
        return f"- {record_id}: {text.lower()}."
    if text == "Missing name":
        return f"- {record_id}: name is blank."
    if text == "Missing birth date":
        return f"- {record_id}: date of birth is blank."
    if text == "Birth date in the future":
        return f"- {record_id}: date of birth {value} is in the future."
    if text == "Invalid list_type":
        return f"- {record_id}: list_type is '{value}'; expected SANCTIONS or PEP."
    if text == "Invalid country code":
        return f"- {record_id}: country code '{value}' is not a valid ISO code."
    if text == "Invalid birth date format":
        return f"- {record_id}: date of birth '{value}' is not in YYYY-MM-DD format."
    return f"- {record_id}: {text} in '{issue['field']}'."


def build_vendor_email(issues, result, decision, as_of):
    """Build a polite email listing the problems and the affected record ids."""
    critical = issues[issues["severity"] == "CRITICAL"]
    warnings = issues[issues["severity"] == "WARNING"]

    lines = [
        f"Subject: Action required: issues in screening list update {as_of.strftime('%d %b %Y')}",
        "",
        "Dear Vendor,",
        "",
        f"We reviewed the screening list update dated {as_of.strftime('%d %b %Y')} "
        "and found the issues below. The update is on hold until they are resolved.",
        "",
        "Critical issues (please correct):",
    ]

    if critical.empty:
        lines.append("- None.")
    else:
        for _, issue in critical.iterrows():
            lines.append(format_email_issue(issue))

    lines.extend(["", "Warnings (please confirm or correct):"])

    if warnings.empty:
        lines.append("- None.")
    else:
        for _, issue in warnings.iterrows():
            lines.append(format_email_issue(issue))

    if not result["removed"].empty:
        lines.extend(["", "Removed records (please confirm these removals were intentional):"])
        for _, record in result["removed"].iterrows():
            lines.append(f"- {record['id']}: {record['name']}")
        lines.append(
            f"These {decision['removed_count']} removals represent "
            f"{decision['removal_rate']:.2f}% of yesterday's "
            f"{decision['total_yesterday']} records, above our 2% review threshold."
        )

    lines.extend(
        [
            "",
            "Please send a corrected file or confirm the intended values. "
            "We will re-run the checks as soon as the update is received.",
            "",
            "Kind regards,",
            "[Your name]",
            "Screening Operations / List Data Handler",
        ]
    )

    return "\n".join(lines)


def main():
    yesterday = load_list(YESTERDAY_FILE)
    today = load_list(TODAY_FILE)
    result = compare_lists(yesterday, today)
    print_comparison(result)

    as_of = pd.Timestamp.today().normalize()
    issues = run_quality_checks(today, as_of)
    print_issues(issues, as_of)

    decision = make_release_decision(yesterday, result, issues)
    print_decision(decision)

    report_path = write_report(
        REPORT_FILE, yesterday, today, result, issues, decision, as_of
    )
    print(f"\nExcel report saved to: {report_path}")

    if decision["decision"] == "HOLD":
        email = build_vendor_email(issues, result, decision, as_of)
        EMAIL_FILE.write_text(email, encoding="utf-8")
        print(f"Vendor email draft saved to: {EMAIL_FILE}")
        print("\n--- Vendor email draft ---")
        print(email)
    else:
        print("\nNo vendor email needed: decision is RELEASE.")

    if decision["decision"] == "HOLD":
        print("\nExit status: 1 (HOLD)")
        sys.exit(1)

    print("\nExit status: 0 (RELEASE)")


if __name__ == "__main__":
    main()
