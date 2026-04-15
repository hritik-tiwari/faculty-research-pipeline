# Faculty Research Pipeline

A reusable Python pipeline for:

- scraping university faculty directories
- consolidating faculty metadata into CSV/XLSX
- ranking faculty by fit against a student profile and resume
- generating outreach drafts for manual review
- building a lightweight review dashboard

This project started as a Purdue research-outreach workflow, but the structure is now generic enough to adapt to other universities with similar faculty directories.

## What It Does

The pipeline currently supports these stages:

1. Scrape faculty directories into a unified dataset
2. Rank faculty by overlap with your interests, technical profile, and resume
3. Generate optional outreach drafts
4. Build a local review dashboard for manual follow-up

The emphasis is on data collection, ranking, and review workflows. It does not automatically send outreach emails.

## Project Structure

```text
faculty-research-pipeline/
├── config/
│   ├── student_profile.example.json
│   └── student_profile.json
├── data/
│   └── output/
├── build_outreach_dashboard.py
├── generate_email_drafts.py
├── project_config.py
├── rank_faculty.py
├── scrape_purdue_faculty.py
├── select_top_outreach.py
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Setup

Create a virtual environment if you want an isolated install, then install dependencies:

```bash
python -m pip install -r requirements.txt
```

Or:

```bash
python -m pip install .
```

## Configuration

Copy the sample profile and update it with your own details:

```bash
copy config\\student_profile.example.json config\\student_profile.json
```

The ranking script also needs a resume path. Set it with an environment variable:

PowerShell:

```powershell
$env:FACULTY_PIPELINE_RESUME_PATH="C:\path\to\resume.pdf"
```

Git Bash:

```bash
export FACULTY_PIPELINE_RESUME_PATH="/c/path/to/resume.pdf"
```

## Usage

### 1. Scrape faculty directories

```bash
python scrape_purdue_faculty.py
```

Outputs:

- `data/output/purdue_faculty.csv`
- `data/output/purdue_faculty.xlsx`

### 2. Rank faculty by fit

```bash
python rank_faculty.py
```

This updates the faculty sheet with:

- `rank`
- `match_score`
- `match_reason`

If the main Excel workbook is open, a fallback ranked workbook is written to:

- `data/output/purdue_faculty_ranked.xlsx`

### 3. Generate outreach drafts

```bash
python generate_email_drafts.py
```

Outputs:

- `data/output/email_drafts.csv`
- `data/output/drafts/*.md`

### 4. Build the review dashboard

```bash
python build_outreach_dashboard.py
```

Outputs:

- `data/output/outreach_queue.csv`
- `data/output/outreach_dashboard.html`

### 5. Select the top half automatically

```bash
python select_top_outreach.py
```

Output:

- `data/output/top_outreach_candidates.csv`

## Current Purdue Coverage

The scraper currently includes custom parsing logic for:

- Computer Science
- Electrical and Computer Engineering
- Statistics
- Mathematics
- Daniels School of Business

These parsers are page-structure-specific and may require updates if the university changes its site layout.

## Ranking Logic

The ranking system uses:

- your declared interests from `config/student_profile.json`
- terms extracted from your resume PDF
- department-level weighting
- topic overlap in faculty title and research areas

It is intentionally heuristic and explainable rather than opaque.

## Notes on Publishing

Before pushing this repo publicly:

- keep `config/student_profile.json` private
- avoid committing generated outputs in `data/output/`
- use the sample config file for documentation
- set your resume path with an environment variable instead of hardcoding it

## Limitations

- faculty pages are not standardized across departments
- some departments expose richer research metadata than others
- ranking quality depends on the quality of scraped research areas
- outreach draft generation is a convenience layer, not a guarantee of good fit

## Future Improvements

- move department parsers into separate modules
- add a proper CLI with arguments
- support more universities
- enrich faculty rows from lab pages or publication sources
- add tests for parser stability
