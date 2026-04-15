from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = DATA_DIR / "output"
DRAFTS_DIR = OUTPUT_DIR / "drafts"

FACULTY_CSV = OUTPUT_DIR / "purdue_faculty.csv"
FACULTY_XLSX = OUTPUT_DIR / "purdue_faculty.xlsx"
FACULTY_RANKED_XLSX = OUTPUT_DIR / "purdue_faculty_ranked.xlsx"
EMAIL_DRAFTS_CSV = OUTPUT_DIR / "email_drafts.csv"
OUTREACH_QUEUE_CSV = OUTPUT_DIR / "outreach_queue.csv"
OUTREACH_DASHBOARD_HTML = OUTPUT_DIR / "outreach_dashboard.html"
TOP_OUTREACH_CSV = OUTPUT_DIR / "top_outreach_candidates.csv"

PROFILE_JSON = CONFIG_DIR / "student_profile.json"
PROFILE_EXAMPLE_JSON = CONFIG_DIR / "student_profile.example.json"


def ensure_project_dirs() -> None:
    CONFIG_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)


def get_resume_path() -> Path:
    resume_path = os.environ.get("FACULTY_PIPELINE_RESUME_PATH", "").strip()
    if not resume_path:
        raise FileNotFoundError(
            "Set FACULTY_PIPELINE_RESUME_PATH to a local resume PDF before running rank_faculty.py."
        )
    return Path(resume_path)
