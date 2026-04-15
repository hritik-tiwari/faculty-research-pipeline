from __future__ import annotations

import csv
import math

from project_config import EMAIL_DRAFTS_CSV, TOP_OUTREACH_CSV, ensure_project_dirs


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def to_score(row: dict[str, str]) -> tuple[int, str]:
    return int(row.get("priority_score", "0")), row.get("name", "")


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        return

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ensure_project_dirs()
    rows = load_rows(EMAIL_DRAFTS_CSV)
    ranked = sorted(rows, key=to_score, reverse=True)

    top_count = math.ceil(len(ranked) * 0.5)
    selected = ranked[:top_count]

    for index, row in enumerate(selected, start=1):
        row["selection_group"] = "top_50_percent"
        row["selection_rank"] = str(index)
        row["status"] = "shortlisted"

    write_rows(TOP_OUTREACH_CSV, selected)

    print(f"Selected {len(selected)} out of {len(ranked)} professors.")
    print(f"Saved shortlist: {TOP_OUTREACH_CSV}")


if __name__ == "__main__":
    main()
