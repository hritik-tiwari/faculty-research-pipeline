from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from project_config import EMAIL_DRAFTS_CSV, OUTREACH_DASHBOARD_HTML, OUTREACH_QUEUE_CSV, ensure_project_dirs


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def read_draft_text(path_str: str) -> str:
    path = Path(path_str)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def parse_draft(raw_text: str) -> tuple[str, str, str]:
    lines = raw_text.splitlines()
    to_line = ""
    subject_line = ""
    body_start = 0

    for index, line in enumerate(lines):
        if line.startswith("To: "):
            to_line = line.removeprefix("To: ").strip()
        elif line.startswith("Subject: "):
            subject_line = line.removeprefix("Subject: ").strip()
        elif not line.strip() and index >= 1:
            body_start = index + 1
            break

    body = "\n".join(lines[body_start:]).strip()
    return to_line, subject_line, body


def write_queue_csv(rows: list[dict[str, str]], path: Path) -> None:
    if not rows:
        return

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def build_card(row: dict[str, str]) -> str:
    escaped_body = html.escape(row["body"])
    escaped_match = html.escape(row.get("match_reason", ""))
    escaped_research = html.escape(row.get("research_areas", ""))
    escaped_name = html.escape(row.get("name", ""))
    escaped_email = html.escape(row.get("email", ""))
    escaped_department = html.escape(row.get("department", ""))
    escaped_status = html.escape(row.get("status", "review_needed"))
    escaped_profile = html.escape(row.get("profile_url", ""))

    body_js = json.dumps(row["body"])
    subject_js = json.dumps(row["subject"])
    email_js = json.dumps(row["email"])

    return f"""
    <article class="card" data-name="{escaped_name.lower()}" data-department="{escaped_department.lower()}" data-status="{escaped_status.lower()}">
      <div class="card-top">
        <div>
          <p class="score">Score {html.escape(row.get("priority_score", "0"))}</p>
          <h2>{escaped_name}</h2>
          <p class="meta">{escaped_department} - {html.escape(row.get("campus", ""))}</p>
        </div>
        <span class="status">{escaped_status}</span>
      </div>
      <p class="email"><a href="mailto:{escaped_email}">{escaped_email}</a></p>
      <p><strong>Why this fit:</strong> {escaped_match or "General outreach based on your profile."}</p>
      <p><strong>Research areas:</strong> {escaped_research or "Not listed in the directory export."}</p>
      <p><a href="{escaped_profile}" target="_blank" rel="noreferrer">Open faculty profile</a></p>
      <div class="actions">
        <button type="button" onclick='copyText({subject_js})'>Copy subject</button>
        <button type="button" onclick='copyText({body_js})'>Copy body</button>
        <button type="button" onclick='openMailto({email_js}, {subject_js}, {body_js})'>Open mail draft</button>
      </div>
      <pre>{escaped_body}</pre>
    </article>
    """


def build_department_options(rows: list[dict[str, str]]) -> str:
    departments = sorted({row.get("department", "") for row in rows if row.get("department", "")})
    return "\n".join(
        f'<option value="{html.escape(department)}">{html.escape(department)}</option>' for department in departments
    )


def build_html(rows: list[dict[str, str]]) -> str:
    cards = "\n".join(build_card(row) for row in rows)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Outreach Dashboard</title>
  <style>
    :root {{
      --bg: #f5f1ea;
      --panel: #fffdf9;
      --line: #e3d8c9;
      --text: #1d1b18;
      --muted: #645d54;
      --accent: #8d4d2f;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", sans-serif;
      background: linear-gradient(180deg, #f8f4ed 0%, #efe7dc 100%);
      color: var(--text);
    }}
    .page {{
      width: min(1200px, calc(100% - 32px));
      margin: 0 auto;
      padding: 28px 0 40px;
    }}
    .hero, .controls, .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 20px;
      box-shadow: 0 12px 30px rgba(61, 39, 24, 0.08);
    }}
    .hero {{
      padding: 24px;
      margin-bottom: 18px;
    }}
    .hero h1 {{ margin: 0 0 8px; }}
    .hero p {{ margin: 0; color: var(--muted); line-height: 1.6; }}
    .controls {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      padding: 16px;
      margin-bottom: 18px;
    }}
    .controls input, .controls select {{
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--line);
      min-width: 220px;
      font: inherit;
      background: #fff;
    }}
    .grid {{
      display: grid;
      gap: 14px;
    }}
    .card {{
      padding: 18px;
    }}
    .card-top {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
    }}
    .card h2 {{ margin: 0 0 4px; font-size: 1.2rem; }}
    .score, .meta, .email, .status {{
      color: var(--muted);
      margin: 0 0 8px;
    }}
    .status {{
      background: #f1e6d9;
      border-radius: 999px;
      padding: 6px 10px;
      color: var(--accent);
      white-space: nowrap;
    }}
    .actions {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin: 14px 0;
    }}
    button {{
      border: 0;
      border-radius: 12px;
      padding: 10px 14px;
      background: #8d4d2f;
      color: #fff;
      font: inherit;
      cursor: pointer;
    }}
    pre {{
      white-space: pre-wrap;
      background: #faf7f2;
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 14px;
      margin: 0;
      line-height: 1.55;
      font-family: Consolas, monospace;
      font-size: 0.92rem;
    }}
    .hidden {{ display: none; }}
    .notice {{
      color: var(--muted);
      margin-top: 10px;
    }}
  </style>
</head>
<body>
  <div class="page">
    <section class="hero">
      <h1>Professor Outreach Dashboard</h1>
      <p>This page helps you review and send outreach drafts manually from your own email. Copy the subject and body, open the faculty profile if needed, and send only the drafts you are comfortable with.</p>
      <p class="notice">Total drafts: {len(rows)}</p>
    </section>

    <section class="controls">
      <input id="search" type="search" placeholder="Search name, research area, or email">
      <select id="department">
        <option value="">All departments</option>
        {build_department_options(rows)}
      </select>
      <select id="status">
        <option value="">All statuses</option>
        <option value="review_needed">review_needed</option>
        <option value="ready_to_send">ready_to_send</option>
        <option value="sent">sent</option>
      </select>
    </section>

    <section id="grid" class="grid">
      {cards}
    </section>
  </div>

  <script>
    const searchInput = document.getElementById("search");
    const departmentInput = document.getElementById("department");
    const statusInput = document.getElementById("status");
    const cards = Array.from(document.querySelectorAll(".card"));

    function normalize(text) {{
      return text.toLowerCase();
    }}

    function applyFilters() {{
      const query = normalize(searchInput.value.trim());
      const department = normalize(departmentInput.value);
      const status = normalize(statusInput.value);

      cards.forEach((card) => {{
        const haystack = normalize(card.innerText);
        const matchesQuery = !query || haystack.includes(query);
        const matchesDepartment = !department || card.dataset.department === department;
        const matchesStatus = !status || card.dataset.status === status;
        card.classList.toggle("hidden", !(matchesQuery && matchesDepartment && matchesStatus));
      }});
    }}

    async function copyText(text) {{
      await navigator.clipboard.writeText(text);
    }}

    function openMailto(email, subject, body) {{
      const url = `mailto:${{email}}?subject=${{encodeURIComponent(subject)}}&body=${{encodeURIComponent(body)}}`;
      window.location.href = url;
    }}

    searchInput.addEventListener("input", applyFilters);
    departmentInput.addEventListener("change", applyFilters);
    statusInput.addEventListener("change", applyFilters);
  </script>
</body>
</html>
"""


def main() -> None:
    ensure_project_dirs()
    rows = load_rows(EMAIL_DRAFTS_CSV)
    queue_rows: list[dict[str, str]] = []

    for row in rows:
        to_email, subject, body = parse_draft(read_draft_text(row.get("draft_file", "")))
        queue_rows.append(
            {
                **row,
                "to_email": to_email or row.get("email", ""),
                "subject": subject or row.get("subject", ""),
                "body": body,
            }
        )

    write_queue_csv(queue_rows, OUTREACH_QUEUE_CSV)
    OUTREACH_DASHBOARD_HTML.write_text(build_html(queue_rows), encoding="utf-8")
    print(f"Saved queue CSV: {OUTREACH_QUEUE_CSV}")
    print(f"Saved dashboard: {OUTREACH_DASHBOARD_HTML}")


if __name__ == "__main__":
    main()
