"""Step 1: load both vendor files and inspect what we received."""

from pathlib import Path

from checker import load_list, missing_mask

BASE_DIR = Path(__file__).parent
YESTERDAY_FILE = BASE_DIR / "list_yesterday.csv"
TODAY_FILE = BASE_DIR / "list_today.csv"


def explore(name, df):
    """Print basic facts about one list."""
    print(f"\n=== {name} ===")
    print(f"Rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")
    print(f"Data types:\n{df.dtypes.to_string()}")

    print("\nFirst 5 rows:")
    print(df.head().to_string(index=False))

    print("\nEmpty/blank values per column:")
    print(df.apply(missing_mask).sum().to_string())

    duplicate_ids = df["id"].duplicated(keep=False).sum()
    print(f"\nRows with a duplicated id: {duplicate_ids}")
    print("\nlist_type values:")
    print(df["list_type"].value_counts(dropna=False).to_string())


def main():
    yesterday = load_list(YESTERDAY_FILE)
    today = load_list(TODAY_FILE)

    explore("YESTERDAY", yesterday)
    explore("TODAY", today)


if __name__ == "__main__":
    main()
