from __future__ import annotations

import csv
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from bs4 import NavigableString
from openpyxl import Workbook

from project_config import FACULTY_CSV, FACULTY_XLSX, OUTPUT_DIR, ensure_project_dirs


USER_AGENT = "Mozilla/5.0 (compatible; FacultyResearchPipeline/1.0)"


@dataclass(frozen=True)
class DirectoryConfig:
    department: str
    directory_url: str
    profile_prefix: str
    default_campus: str = ""
    mode: str = "profile_pages"
    extra_urls: tuple[str, ...] = ()


DIRECTORIES = [
    DirectoryConfig(
        department="Computer Science",
        directory_url="https://www.cs.purdue.edu/people/faculty/",
        profile_prefix="https://www.cs.purdue.edu/people/faculty/",
        default_campus="West Lafayette",
    ),
    DirectoryConfig(
        department="Electrical and Computer Engineering",
        directory_url="https://engineering.purdue.edu/ECE/People/Faculty/WestLafayette",
        profile_prefix="https://engineering.purdue.edu/ECE/People/Faculty/",
        default_campus="West Lafayette",
        mode="directory_cards",
    ),
    DirectoryConfig(
        department="Statistics",
        directory_url="https://www.stat.purdue.edu/people/faculty/",
        profile_prefix="https://www.stat.purdue.edu/people/faculty/",
        default_campus="West Lafayette",
    ),
    DirectoryConfig(
        department="Mathematics",
        directory_url="https://www.math.purdue.edu/people/faculty",
        profile_prefix="https://www.math.purdue.edu/people/faculty",
        default_campus="West Lafayette",
        mode="math_directory",
    ),
    DirectoryConfig(
        department="Daniels School of Business",
        directory_url="https://business.purdue.edu/academics/scom/faculty.php",
        profile_prefix="https://business.purdue.edu/academics/",
        default_campus="West Lafayette",
        mode="business_departments",
        extra_urls=(
            "https://business.purdue.edu/academics/accounting/faculty.php",
            "https://business.purdue.edu/academics/economics/faculty.php",
            "https://business.purdue.edu/academics/finance/faculty.php",
            "https://business.purdue.edu/academics/mis/faculty.php",
            "https://business.purdue.edu/academics/marketing/faculty.php",
            "https://business.purdue.edu/academics/obhr/faculty.php",
            "https://business.purdue.edu/academics/quantitative-methods/faculty.php",
            "https://business.purdue.edu/academics/scom/faculty.php",
            "https://business.purdue.edu/academics/strategic-management/faculty.php",
        ),
    ),
]


def fetch_html(url: str) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="ignore")


def extract_profile_urls(directory_html: str, profile_prefix: str) -> list[str]:
    soup = BeautifulSoup(directory_html, "html.parser")
    urls: set[str] = set()

    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "").strip()
        if not href:
            continue

        full_url = urljoin(profile_prefix, href)
        if (
            full_url.startswith(profile_prefix)
            and full_url.endswith(".html")
            and not full_url.endswith("/index.html")
        ):
            urls.add(full_url)

    return sorted(urls)


def scrape_profile(config: DirectoryConfig, profile_url: str) -> dict[str, str]:
    html = fetch_html(profile_url)
    soup = BeautifulSoup(html, "html.parser")

    name = clean_text(first_text(soup.select_one("h1")))
    if not name:
        name = profile_url.rsplit("/", 1)[-1].replace(".html", "")

    if config.department == "Statistics":
        details = extract_statistics_profile(soup)
        return {
            "name": name,
            "title": details.get("title", ""),
            "department": config.department,
            "campus": details.get("campus", config.default_campus),
            "email": details.get("email", ""),
            "office": details.get("office", ""),
            "research_areas": details.get("research_areas", ""),
            "profile_url": profile_url,
            "homepage_url": details.get("homepage_url", ""),
        }

    title = extract_title(soup, name)
    campus = extract_campus(config, soup)
    research_areas = extract_research_areas(soup)
    contact = extract_contact_info(soup)
    homepage_url = extract_homepage_url(soup, profile_url)

    return {
        "name": name,
        "title": title,
        "department": config.department,
        "campus": campus,
        "email": contact.get("email", ""),
        "office": contact.get("office", ""),
        "research_areas": research_areas,
        "profile_url": profile_url,
        "homepage_url": homepage_url,
    }


def scrape_directory_cards(config: DirectoryConfig) -> list[dict[str, str]]:
    html = fetch_html(config.directory_url)
    soup = BeautifulSoup(html, "html.parser")
    lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]

    try:
        start_index = lines.index("Faculty - West Lafayette Campus") + 1
    except ValueError:
        return []

    end_markers = {"By Area of Interest", "By Campus", "Discover", "Connect"}
    end_index = len(lines)
    for index in range(start_index, len(lines)):
        if lines[index] in end_markers:
            end_index = index
            break

    roster = lines[start_index:end_index]
    rows: list[dict[str, str]] = []
    index = 0

    while index < len(roster):
        name_parts: list[str] = []
        while index < len(roster):
            line = roster[index]
            if is_title_line(line) or is_email(line):
                break
            if line in {"(he/him)", "(she/her)", "(they/them)"}:
                index += 1
                continue
            name_parts.append(line)
            index += 1

        title_parts: list[str] = []
        while index < len(roster) and not is_email(roster[index]):
            line = roster[index]
            if line in {"(he/him)", "(she/her)", "(they/them)"}:
                index += 1
                continue
            title_parts.append(line.replace("(area chair)", "").strip())
            index += 1

        if index >= len(roster) or not is_email(roster[index]):
            index += 1
            continue

        email = re.search(r"[\w.+-]+@[\w.-]+\.\w+", roster[index]).group(0)
        index += 1

        if index < len(roster) and re.fullmatch(r"\+?[\d(). -]{9,}", roster[index]):
            index += 1

        office = ""
        campus = config.default_campus
        if index < len(roster) and looks_like_office(roster[index]):
            office = roster[index]
            index += 1
        if index < len(roster) and roster[index] in {"West Lafayette", "Indianapolis", "West Lafayette, Indianapolis"}:
            campus = roster[index]
            index += 1

        name = " ".join(name_parts).replace(" (area chair)", "").strip()
        if name and email:
            rows.append(
                {
                    "name": name,
                    "title": " | ".join(deduplicate(title_parts)),
                    "department": config.department,
                    "campus": campus,
                    "email": email,
                    "office": office,
                    "research_areas": "",
                    "profile_url": config.directory_url,
                    "homepage_url": "",
                }
            )

    return rows


def scrape_math_directory(config: DirectoryConfig) -> list[dict[str, str]]:
    html = fetch_html(config.directory_url)
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict[str, str]] = []

    for heading in soup.find_all("h2"):
        name = clean_text(heading.get_text(" ", strip=True))
        if not name:
            continue

        block_lines: list[tuple[str, str]] = []
        homepage_url = ""
        for sibling in heading.next_siblings:
            tag_name = getattr(sibling, "name", None)
            if tag_name == "h2":
                break
            text = clean_text(getattr(sibling, "get_text", lambda *args, **kwargs: str(sibling))(" ", strip=True))
            if text:
                block_lines.append((tag_name or "", text))
            if tag_name == "a":
                href = sibling.get("href", "").strip()
                if text == "Personal Website" and href:
                    homepage_url = urljoin(config.directory_url, href)

        title = ""
        office = ""
        email = ""
        campus = config.default_campus

        for tag_name, line in block_lines:
            if tag_name == "strong" and not title:
                title = line
                if "Indianapolis" in line:
                    campus = "Indianapolis"
                continue
            if tag_name == "a" and is_email(line):
                email = line
                continue
            if tag_name == "div" and looks_like_office(line) and not office:
                office = line
                continue
            if not title and not is_email(line):
                if not re.search(r"\b\d{3}[- ]?\d{2,}", line) and "University" not in line:
                    title = line
                    if "Indianapolis" in line:
                        campus = "Indianapolis"
            elif is_email(line):
                email = line
            elif looks_like_office(line):
                office = line

        if name and email:
            rows.append(
                {
                    "name": name,
                    "title": title,
                    "department": config.department,
                    "campus": campus,
                    "email": email,
                    "office": office,
                    "research_areas": "",
                    "profile_url": config.directory_url,
                    "homepage_url": homepage_url,
                }
            )

    return rows


def scrape_business_departments(config: DirectoryConfig) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for url in config.extra_urls:
        print(f"  Business page: {url}")
        html = fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        rows.extend(parse_business_department_page(config, url, soup))
    return rows


def parse_business_department_page(config: DirectoryConfig, source_url: str, soup: BeautifulSoup) -> list[dict[str, str]]:
    lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    rows: list[dict[str, str]] = []
    try:
        index = next(i for i, line in enumerate(lines) if line.endswith("Faculty") and "Purdue Business" not in line) + 1
    except StopIteration:
        index = 0

    while index < len(lines):
        line = lines[index]
        if line in BUSINESS_IGNORED_LINES:
            index += 1
            continue
        if line.startswith("Image:"):
            index += 1
            continue
        name_prefix = ""
        if line == "Emeritus":
            name_prefix = "Emeritus "
            index += 1
            if index >= len(lines):
                break
            line = lines[index]
        if not looks_like_business_name(line, lines, index):
            index += 1
            continue

        name = f"{name_prefix}{line}".strip()
        index += 1

        if index < len(lines) and lines[index].startswith("/ Ph.D."):
            title = ""
        else:
            title_parts: list[str] = []
            while index < len(lines):
                current = lines[index]
                if current.startswith("Areas of Interest:"):
                    break
                if current.startswith("Office"):
                    break
                if current.startswith("Phone"):
                    break
                if current.startswith("Email:"):
                    break
                if current in {"Personal Homepage", "Short Bio", "Research & Publications", "* * *"}:
                    break
                if current.startswith("Image:"):
                    break
                if looks_like_person_name(current):
                    break
                title_parts.append(current)
                index += 1
            title = " | ".join(deduplicate(title_parts))

        research_areas = ""
        office = ""
        email = ""
        homepage_url = ""

        while index < len(lines):
            current = lines[index]
            if current == "* * *":
                index += 1
                break
            if current.startswith("Image:"):
                break
            if current in BUSINESS_IGNORED_LINES:
                index += 1
                continue
            if looks_like_business_name(current, lines, index) and email:
                break
            if current.startswith("Areas of Interest:"):
                research_areas = current.removeprefix("Areas of Interest:").strip()
                if not research_areas and index + 1 < len(lines):
                    next_line = lines[index + 1]
                    if not next_line.startswith("Office"):
                        research_areas = next_line
                        index += 1
                index += 1
                continue
            if current.startswith("Office"):
                office = current.split(":", 1)[1].strip() if ":" in current else ""
                if not office and index + 1 < len(lines):
                    office = lines[index + 1]
                    index += 1
                index += 1
                continue
            if current.startswith("Phone"):
                index += 1
                continue
            if current.startswith("Email:"):
                email = current.removeprefix("Email:").strip()
                if not email and index + 1 < len(lines):
                    email = lines[index + 1]
                    index += 1
                index += 1
                continue
            if current == "Personal Homepage":
                homepage_url = source_url
                index += 1
                continue
            index += 1

        if name and email:
            rows.append(
                {
                    "name": name,
                    "title": title,
                    "department": config.department,
                    "campus": config.default_campus,
                    "email": email,
                    "office": office,
                    "research_areas": research_areas,
                    "profile_url": source_url,
                    "homepage_url": homepage_url,
                }
            )

    return rows


def extract_statistics_profile(soup: BeautifulSoup) -> dict[str, str]:
    heading = soup.select_one("h1")
    if not heading:
        return {
            "title": "",
            "campus": "West Lafayette",
            "email": "",
            "office": "",
            "research_areas": "",
            "homepage_url": "",
        }

    lines: list[str] = []
    for element in heading.find_all_next():
        tag_name = getattr(element, "name", None)
        if tag_name == "h4":
            break
        if tag_name == "h2":
            header_text = clean_text(element.get_text(" ", strip=True))
            if header_text != "Research Interests":
                break
        if tag_name == "li":
            text = clean_text(element.get_text(" ", strip=True))
            if text:
                lines.append(text)

    title = ""
    email = ""
    office = ""
    homepage_url = ""
    research_areas: list[str] = []
    in_research = False

    for line in lines:
        if line == "Research Interests":
            in_research = True
            continue
        if line.startswith("E-mail:"):
            email = line.removeprefix("E-mail:").strip()
            continue
        if line.startswith("Homepage:"):
            homepage_url = line.removeprefix("Homepage:").strip()
            continue
        if line.startswith("Fax:"):
            continue
        if in_research:
            research_areas.append(line)
            continue
        if not title:
            title = line
        elif looks_like_office(line) and not office:
            office = line

    if not research_areas:
        research_header = find_header(soup, "Research Interests")
        if research_header:
            for item in research_header.find_all_next("li"):
                prev_header = item.find_previous(["h2", "h3", "h4"])
                if prev_header and clean_text(prev_header.get_text(" ", strip=True)) != "Research Interests":
                    break
                text = clean_text(item.get_text(" ", strip=True))
                if text:
                    research_areas.append(text)

    return {
        "title": title,
        "campus": "West Lafayette",
        "email": email,
        "office": office,
        "research_areas": "; ".join(deduplicate(research_areas)),
        "homepage_url": homepage_url,
    }


def extract_title(soup: BeautifulSoup, name: str) -> str:
    heading = soup.select_one("h1")
    if not heading:
        return ""

    titles: list[str] = []
    for element in heading.next_elements:
        if getattr(element, "name", None) in {"h2", "h3", "h4"}:
            break
        if not isinstance(element, NavigableString):
            continue
        text = clean_text(str(element))
        if not text:
            continue
        if text == name:
            continue
        if "Joined department:" in text:
            break
        if len(text) < 120 and not looks_like_noise(text) and not text.startswith("Image:"):
            titles.append(text.replace("↓More", "").replace("â†“More", "").strip(" |"))
        if len(titles) >= 2:
            break

    return " | ".join(deduplicate(titles))


def extract_campus(config: DirectoryConfig, soup: BeautifulSoup) -> str:
    title_text = extract_title(soup, "")
    if "Indianapolis" in title_text and "West Lafayette" in title_text:
        return "West Lafayette, Indianapolis"
    if "Indianapolis" in title_text:
        return "Indianapolis"
    if "West Lafayette" in title_text:
        return "West Lafayette"
    return config.default_campus


def extract_research_areas(soup: BeautifulSoup) -> str:
    section_header = find_header(soup, "Research Areas")
    if not section_header:
        return ""

    areas: list[str] = []
    for element in section_header.find_all_next():
        if getattr(element, "name", None) in {"h2", "h3"}:
            if clean_text(element.get_text(" ", strip=True)) != "Research Areas":
                break
        if getattr(element, "name", None) == "a":
            text = clean_text(element.get_text(" ", strip=True))
            href = element.get("href", "")
            if text and "/research/" not in href:
                areas.append(text)
        if getattr(element, "name", None) == "li":
            text = clean_text(element.get_text(" ", strip=True))
            if text:
                areas.append(text)

    return "; ".join(deduplicate(areas))


def extract_contact_info(soup: BeautifulSoup) -> dict[str, str]:
    section_header = find_header(soup, "Contact Info")
    if not section_header:
        return {"email": "", "office": ""}

    block_texts: list[str] = []
    for element in section_header.find_all_next():
        if getattr(element, "name", None) in {"h2", "h3", "h4"}:
            if clean_text(element.get_text(" ", strip=True)) != "Contact Info":
                break
        text = clean_text(element.get_text(" ", strip=True))
        if text:
            block_texts.append(text)
        if len(block_texts) >= 6:
            break

    email = ""
    office = ""
    for text in block_texts:
        if not email:
            match = re.search(r"[\w.+-]+@[\w.-]+\.\w+", text)
            if match:
                email = match.group(0)
                continue
        if not office and looks_like_office(text):
            office = text

    return {"email": email, "office": office}


def extract_homepage_url(soup: BeautifulSoup, profile_url: str) -> str:
    websites_header = find_header(soup, "Websites")
    if not websites_header:
        return ""

    for anchor in websites_header.find_all_next("a", href=True):
        href = anchor.get("href", "").strip()
        text = clean_text(anchor.get_text(" ", strip=True))
        if getattr(anchor.find_previous(["h2", "h3"]), "get_text", None):
            previous_header = clean_text(anchor.find_previous(["h2", "h3"]).get_text(" ", strip=True))
            if previous_header != "Websites":
                break
        if href and href != profile_url and "purdue.edu" not in href.lower():
            return urljoin(profile_url, href)
        if href and text.lower() in {"my homepage", "homepage", "lab", "website"}:
            return urljoin(profile_url, href)

    return ""


def find_header(soup: BeautifulSoup, text: str):
    for tag_name in ("h2", "h3", "h4"):
        for header in soup.find_all(tag_name):
            if clean_text(header.get_text(" ", strip=True)) == text:
                return header
    return None


def first_text(node) -> str:
    if not node:
        return ""
    return node.get_text(" ", strip=True)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def deduplicate(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def looks_like_office(text: str) -> bool:
    lowered = text.lower()
    return len(text) < 80 and any(
        marker in lowered
        for marker in ("lwsn", "haas", "room", "office", "dsai", "bhee", "msee", "wang", "brk", "arms", "mjis", "bbc")
    )


def looks_like_noise(text: str) -> bool:
    lowered = text.lower()
    return lowered.startswith("helpful links") or lowered.startswith("quick links")


def is_email(text: str) -> bool:
    return bool(re.fullmatch(r"[\w.+-]+@[\w.-]+\.\w+", text))


def is_title_line(text: str) -> bool:
    lowered = text.lower()
    keywords = (
        "professor",
        "lecturer",
        "director",
        "president",
        "assistant",
        "associate",
        "emeritus",
        "practice",
        "scientific",
        "chair",
        "dean",
    )
    return any(keyword in lowered for keyword in keywords)


def looks_like_person_name(text: str) -> bool:
    if len(text) > 80 or "@" in text or ":" in text:
        return False
    words = text.replace('"', "").replace(".", "").replace("-", " ").split()
    if len(words) < 2 or len(words) > 5:
        return False
    return all(word[:1].isupper() for word in words if word)


BUSINESS_IGNORED_LINES = {
    "* * *",
    "Short Bio",
    "Personal Homepage",
    "|",
    "Previous",
    "Next",
    "1",
    "2",
}


def looks_like_business_name(text: str, lines: list[str], index: int) -> bool:
    if text in BUSINESS_IGNORED_LINES:
        return False
    if not looks_like_person_name(text):
        return False
    if index + 1 >= len(lines):
        return False
    next_line = lines[index + 1]
    if next_line in BUSINESS_IGNORED_LINES:
        return False
    return (
        next_line.startswith("/ Ph.D.")
        or is_title_line(next_line)
        or next_line in {"Lecturer", "Professor", "Emeritus"}
    )


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    if not rows:
        return

    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_xlsx(rows: list[dict[str, str]], path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Faculty"

    headers = list(rows[0].keys()) if rows else []
    sheet.append(headers)

    for row in rows:
        sheet.append([row.get(header, "") for header in headers])

    for column in sheet.columns:
        max_length = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[column[0].column_letter].width = min(max_length + 2, 50)

    workbook.save(path)


def load_existing_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []

    with path.open("r", newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def deduplicate_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str, str]] = set()
    unique_rows: list[dict[str, str]] = []

    for row in rows:
        key = (
            row.get("department", ""),
            row.get("profile_url", ""),
            row.get("email", "").lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(row)

    return unique_rows


def main() -> None:
    ensure_project_dirs()
    csv_path = FACULTY_CSV
    xlsx_path = FACULTY_XLSX
    all_rows = load_existing_rows(csv_path)

    # Remove departments we are about to rescrape so updated parsers can refresh those rows cleanly.
    configured_departments = {config.department for config in DIRECTORIES}
    all_rows = [row for row in all_rows if row.get("department") not in configured_departments]

    for config in DIRECTORIES:
        print(f"Scraping directory: {config.department}")
        if config.mode == "directory_cards":
            department_rows = scrape_directory_cards(config)
            print(f"  Found {len(department_rows)} directory rows.")
            all_rows.extend(department_rows)
            continue
        if config.mode == "math_directory":
            department_rows = scrape_math_directory(config)
            print(f"  Found {len(department_rows)} directory rows.")
            all_rows.extend(department_rows)
            continue
        if config.mode == "business_departments":
            department_rows = scrape_business_departments(config)
            print(f"  Found {len(department_rows)} directory rows.")
            all_rows.extend(department_rows)
            continue

        directory_html = fetch_html(config.directory_url)
        profile_urls = extract_profile_urls(directory_html, config.profile_prefix)

        for index, profile_url in enumerate(profile_urls, start=1):
            print(f"[{index}/{len(profile_urls)}] {profile_url}")
            try:
                row = scrape_profile(config, profile_url)
            except Exception as error:
                print(f"  Skipped due to error: {error}")
                continue

            if row["name"]:
                all_rows.append(row)
            time.sleep(0.2)

    all_rows = deduplicate_rows(all_rows)
    write_csv(all_rows, csv_path)
    try:
        write_xlsx(all_rows, xlsx_path)
    except PermissionError:
        print(f"Could not write Excel file because it appears to be open: {xlsx_path}")

    print(f"\nSaved {len(all_rows)} faculty rows.")
    print(f"CSV:  {csv_path}")
    print(f"XLSX: {xlsx_path}")


if __name__ == "__main__":
    main()
