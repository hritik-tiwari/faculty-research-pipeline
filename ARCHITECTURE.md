# Architecture

## Overview

This project is a small pipeline for turning messy faculty directory pages into a ranked outreach dataset.

At a high level it does four things:

1. scrape faculty directory pages
2. normalize and merge faculty records into one dataset
3. rank faculty against a student profile and resume
4. optionally generate review artifacts for outreach

## Pipeline

```mermaid
flowchart LR
    A["University Faculty Pages"] --> B["scrape_purdue_faculty.py"]
    B --> C["Unified Faculty Dataset<br/>data/output/purdue_faculty.csv"]
    C --> D["rank_faculty.py"]
    E["Resume PDF + student profile"] --> D
    D --> F["Ranked Faculty Dataset<br/>rank + match_score + match_reason"]
    F --> G["generate_email_drafts.py"]
    G --> H["Draft Files + email_drafts.csv"]
    H --> I["build_outreach_dashboard.py"]
    I --> J["Local Review Dashboard"]
    H --> K["select_top_outreach.py"]
    K --> L["Shortlist CSV"]
```

## Main Files

- `scrape_purdue_faculty.py`
  Collects faculty data from supported department pages and writes a combined CSV/XLSX dataset.

- `rank_faculty.py`
  Reads the faculty dataset, extracts terms from a resume, combines them with profile interests, and assigns a rank and score.

- `generate_email_drafts.py`
  Builds draft outreach emails from the ranked faculty dataset and a user profile.

- `build_outreach_dashboard.py`
  Creates a local HTML dashboard for reviewing generated drafts.

- `select_top_outreach.py`
  Produces a shortlist such as the top 50 percent of candidates.

- `project_config.py`
  Centralizes paths for config, generated data, and expected files.

## Data Flow

### 1. Scraping

The scraper supports multiple department-specific parsing strategies because university pages are not standardized.

Examples:
- profile-page parsing for departments like CS and Statistics
- roster-style parsing for ECE
- custom directory parsing for Mathematics
- department-page parsing for Daniels School of Business

All records are normalized into the same schema:

- `name`
- `title`
- `department`
- `campus`
- `email`
- `office`
- `research_areas`
- `profile_url`
- `homepage_url`

### 2. Ranking

The ranking stage uses:

- declared interests from `config/student_profile.json`
- extracted terms from a resume PDF
- department weighting
- keyword overlap in faculty title and research areas

The output adds:

- `rank`
- `match_score`
- `match_reason`

This is a transparent heuristic ranker, not a learned model.

### 3. Outreach Preparation

The outreach stage is intentionally review-first.

It can:

- generate draft emails
- create a searchable review dashboard
- build shortlist CSV files

It does not automatically send emails.

## Design Choices

- Keep scripts simple and readable instead of building a heavy framework
- Store generated outputs under `data/output`
- Keep user-specific configuration in `config`
- Prefer explicit heuristic ranking so users can understand why someone ranked highly

## Current Limitations

- Parsers are tightly coupled to current Purdue page layouts
- Some departments expose better metadata than others
- Business-school pages remain noisier than science/engineering pages
- Ranking quality depends on the quality of scraped research areas

## Good Next Steps

- split department parsers into separate modules
- add tests for parser stability
- add CLI flags for department subsets and output paths
- support more universities
- improve ranking with embeddings or publication metadata
