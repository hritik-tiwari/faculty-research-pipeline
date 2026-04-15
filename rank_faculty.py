from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from pypdf import PdfReader

from project_config import FACULTY_CSV, FACULTY_RANKED_XLSX, FACULTY_XLSX, ensure_project_dirs, get_resume_path


PROFILE_TERMS = {
    "artificial intelligence": 8,
    "machine learning": 8,
    "agents": 6,
    "natural language processing": 6,
    "nlp": 6,
    "data science": 8,
    "statistics": 7,
    "predictive modeling": 7,
    "regression": 7,
    "regression analysis": 7,
    "forecasting": 8,
    "time series": 8,
    "transformer": 7,
    "genai": 7,
    "generative ai": 7,
    "causal inference": 6,
    "a/b testing": 6,
    "experimental design": 6,
    "optimization": 6,
    "data mining": 6,
    "analytics": 6,
    "business analytics": 5,
    "python": 4,
    "pytorch": 3,
    "sql": 3,
}


DEPARTMENT_BONUS = {
    "Computer Science": 14,
    "Statistics": 13,
    "Mathematics": 8,
    "Electrical and Computer Engineering": 8,
    "Daniels School of Business": 7,
}


NEGATIVE_TERMS = {
    "accounting": -5,
    "auditing": -4,
    "taxation": -4,
    "sports": -2,
    "supply chain": -1,
}


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def save_csv(rows: list[dict[str, str]], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def save_xlsx(rows: list[dict[str, str]], path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Faculty"

    headers = list(rows[0].keys())
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header, "") for header in headers])

    for column in sheet.columns:
        max_length = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[column[0].column_letter].width = min(max_length + 2, 50)

    workbook.save(path)


def extract_resume_text(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def compile_resume_terms(resume_text: str) -> dict[str, int]:
    text = normalize(resume_text)
    boosts = Counter()

    custom_terms = [
        "transformer-based forecasting",
        "predictive models",
        "genai solutions",
        "data-driven optimization",
        "multi-touch attribution",
        "marketing mix modeling",
        "time series forecasting",
        "nlp",
        "regression analysis",
        "a/b testing",
        "causal inference",
        "experimental design",
        "optimization",
        "python",
        "sql",
        "pytorch",
        "statistics",
        "data science",
        "machine learning",
    ]

    for term in custom_terms:
        if term in text:
            boosts[term] += 1

    weighted = {term: PROFILE_TERMS.get(term, 4) + 2 * count for term, count in boosts.items()}
    return weighted


def score_row(row: dict[str, str], terms: dict[str, int]) -> tuple[int, str]:
    haystack = normalize(
        " ".join(
            [
                row.get("department", ""),
                row.get("title", ""),
                row.get("research_areas", ""),
            ]
        )
    )

    score = DEPARTMENT_BONUS.get(row.get("department", ""), 0)
    reasons: list[str] = []

    for term, weight in terms.items():
        if term in haystack:
            score += weight
            reasons.append(term)

    for term, penalty in NEGATIVE_TERMS.items():
        if term in haystack:
            score += penalty

    if "machine learning" in haystack and "statistics" in row.get("department", ""):
        score += 5
    if "data science" in haystack and row.get("department", "") in {"Statistics", "Computer Science"}:
        score += 5
    if "optimization" in haystack and row.get("department", "") == "Daniels School of Business":
        score += 4
    if "forecast" in haystack or "time series" in haystack:
        score += 6
    if "bayesian" in haystack:
        score += 5

    unique_reasons = []
    for reason in reasons:
        if reason not in unique_reasons:
            unique_reasons.append(reason)

    return score, ", ".join(unique_reasons[:4]) or row.get("department", "")


def main() -> None:
    ensure_project_dirs()
    rows = load_rows(FACULTY_CSV)
    resume_text = extract_resume_text(get_resume_path())
    terms = {**PROFILE_TERMS, **compile_resume_terms(resume_text)}

    scored_rows = []
    for row in rows:
        score, reason = score_row(row, terms)
        row["match_score"] = str(score)
        row["match_reason"] = reason
        scored_rows.append(row)

    scored_rows.sort(
        key=lambda row: (
            -int(row.get("match_score", "0")),
            row.get("department", ""),
            row.get("name", ""),
        )
    )

    for index, row in enumerate(scored_rows, start=1):
        row["rank"] = str(index)

    headers = [
        "rank",
        "match_score",
        "match_reason",
        "name",
        "title",
        "department",
        "campus",
        "email",
        "office",
        "research_areas",
        "profile_url",
        "homepage_url",
    ]

    normalized_rows = [{header: row.get(header, "") for header in headers} for row in scored_rows]
    save_csv(normalized_rows, FACULTY_CSV)
    workbook_target = FACULTY_XLSX
    try:
        save_xlsx(normalized_rows, FACULTY_XLSX)
    except PermissionError:
        workbook_target = FACULTY_RANKED_XLSX
        save_xlsx(normalized_rows, workbook_target)

    print(f"Ranked {len(normalized_rows)} faculty rows.")
    print(f"Updated CSV: {FACULTY_CSV}")
    print(f"Updated XLSX: {workbook_target}")


if __name__ == "__main__":
    main()
