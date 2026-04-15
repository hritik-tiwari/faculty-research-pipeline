from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from project_config import DRAFTS_DIR, EMAIL_DRAFTS_CSV, FACULTY_CSV, PROFILE_JSON, ensure_project_dirs


def load_profile(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as profile_file:
        return json.load(profile_file)


def load_faculty(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def normalize_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return {token for token in cleaned.split() if len(token) > 2}


def sentence_case_interest(text: str) -> str:
    return text.strip().replace("AI", "AI")


def build_match_reason(faculty: dict[str, str], interests: list[str]) -> tuple[int, str]:
    research = faculty.get("research_areas", "")
    title = faculty.get("title", "")
    combined = f"{research} {title}"
    faculty_tokens = normalize_tokens(combined)

    best_matches: list[str] = []
    score = 0

    for interest in interests:
        interest_tokens = normalize_tokens(interest)
        if interest_tokens and interest_tokens & faculty_tokens:
            best_matches.append(sentence_case_interest(interest))
            score += len(interest_tokens & faculty_tokens)

    if best_matches:
        unique_matches = []
        for match in best_matches:
            if match not in unique_matches:
                unique_matches.append(match)
        return score, ", ".join(unique_matches[:3])

    if research:
        first_area = research.split(";")[0].strip()
        return 1, first_area

    return 0, faculty.get("department", "your research area")


def build_subject(profile: dict, faculty: dict[str, str]) -> str:
    department = faculty.get("department", "your group")
    looking_for = profile.get("looking_for", "summer research assistant position")
    return f"Prospective {looking_for} - {profile['full_name']} ({department})"


def build_body(profile: dict, faculty: dict[str, str], match_reason: str) -> str:
    professor_name = faculty.get("name", "Professor").strip()
    last_name = professor_name.split()[-1] if professor_name else "Professor"
    program = profile.get("program", "graduate student at Purdue")
    graduation = profile.get("graduation_timeline", "").strip()
    looking_for = profile.get("looking_for", "summer research assistant position")
    skills = ", ".join(profile.get("skills", [])[:4])
    projects = profile.get("projects", [])
    project_line = projects[0] if projects else "I have been building projects that strengthen my applied AI and software skills."
    attachments_note = profile.get("attachments_note", "")
    closing = profile.get("closing", "Thank you for your time.")

    intro = f"My name is {profile['full_name']}, and I am a {program}"
    if graduation:
        intro += f", {graduation}"
    intro += "."

    body_lines = [
        f"Dear Professor {last_name},",
        "",
        intro,
        f"I am reaching out to ask whether you are looking for students for a {looking_for} in your group.",
        f"I am especially interested in your work related to {match_reason}.",
        f"My current background includes {skills}.",
        project_line,
    ]

    if attachments_note:
        body_lines.append(attachments_note)

    body_lines.extend(
        [
            "",
            "If there is any opportunity to contribute this summer, I would be grateful for the chance to speak with you.",
            closing,
            "",
            f"Best regards,",
            profile["full_name"],
            profile.get("preferred_sender_email", ""),
        ]
    )

    return "\n".join(body_lines).strip()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "draft"


def save_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> None:
    if not PROFILE_JSON.exists():
        raise FileNotFoundError(
            "Missing student_profile.json. Copy student_profile.example.json to student_profile.json and fill in your details."
        )

    ensure_project_dirs()

    profile = load_profile(PROFILE_JSON)
    faculty_rows = load_faculty(FACULTY_CSV)
    interests = profile.get("research_interests", [])

    generated_rows: list[dict[str, str]] = []

    for faculty in faculty_rows:
        email = faculty.get("email", "").strip()
        if not email:
            continue

        score, match_reason = build_match_reason(faculty, interests)
        subject = build_subject(profile, faculty)
        body = build_body(profile, faculty, match_reason)
        draft_filename = f"{slugify(faculty.get('name', 'professor'))}.md"
        draft_path = DRAFTS_DIR / draft_filename

        save_text(
            draft_path,
            "\n".join(
                [
                    f"To: {email}",
                    f"Subject: {subject}",
                    "",
                    body,
                ]
            ),
        )

        generated_rows.append(
            {
                "priority_score": str(score),
                "name": faculty.get("name", ""),
                "department": faculty.get("department", ""),
                "campus": faculty.get("campus", ""),
                "email": email,
                "research_areas": faculty.get("research_areas", ""),
                "profile_url": faculty.get("profile_url", ""),
                "match_reason": match_reason,
                "subject": subject,
                "draft_file": str(draft_path),
                "status": "review_needed",
            }
        )

    generated_rows.sort(key=lambda row: int(row["priority_score"]), reverse=True)

    with EMAIL_DRAFTS_CSV.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(generated_rows[0].keys()))
        writer.writeheader()
        writer.writerows(generated_rows)

    print(f"Generated {len(generated_rows)} email drafts.")
    print(f"Draft index: {EMAIL_DRAFTS_CSV}")
    print(f"Draft files: {DRAFTS_DIR}")


if __name__ == "__main__":
    main()
