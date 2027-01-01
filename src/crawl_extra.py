"""Add important TU pages that the crawler missed, because they are only linked in the website menu."""
import json
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from web import HEADERS, PAUSE_SECONDS

PAGES_FILE = Path("data/raw/pages.json")
PAGE_DIR = Path("data/raw/pages")
EXTRA_PAGES = [
    "https://www.tu.berlin/en/studying/applying-and-enrolling/dates-deadlines",
    "https://www.tu.berlin/en/studierendensekretariat/dates-deadlines-for-application-and-enrollment-at-tu-berlin",
    # Added 1 Jan 2027 after the pilot: central pages that the crawler missed (only linked in the menu).
    # Application checklists (which documents)
    "https://www.tu.berlin/en/studierendensekretariat/checklist-for-application-and-registration",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/masters-application-enrollment/application/application-for-graduates-of-german-universities-also-tu-berlin/checklist-for-graduates-of-german-universities-also-tu-berlin",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/masters-application-enrollment/application/applying-with-a-primary-university-degree-from-a-foreign-university/checklist-documents-for-applicants-with-a-primary-university-degree-from-a-foreign-university",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/masters-application-enrollment/application/applying-with-a-primary-university-degree-from-a-foreign-university/country-specific-requirements",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/enrollment-checklist",
    # How to apply, step by step
    "https://www.tu.berlin/en/studying/applying-and-enrolling",
    "https://www.tu.berlin/en/studierendensekretariat/bachelors-application-enrollment/prospective-students-with-a-german-higher-education-entrance-qualification/application-and-registration/application-for-first-degree-semester",
    "https://www.tu.berlin/en/studierendensekretariat/bachelors-application-enrollment/prospective-students-with-an-international-higher-education-entrance-qualification/application/group-c",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/masters-application-enrollment/application/application-for-graduates-of-german-universities-also-tu-berlin",
    "https://www.tu.berlin/en/i-a-office-of-student-affairs/masters-application-enrollment/application/applying-with-a-primary-university-degree-from-a-foreign-university",
    # Campus life: sports
    "https://www.tu.berlin/en/studying/university-life/culture-sports",
    "https://www.tu.berlin/studienberatung/studyguide/leute-kennenlernen/freizeitangebote/uni-sport",
    # Starting your studies
    "https://www.tu.berlin/en/studienberatung/studyguide/starting-your-studies",
    "https://www.tu.berlin/en/studienberatung/studyguide/starting-your-studies/your-introductory-events",
    "https://www.tu.berlin/en/international/students-1/international-students/international-degree-seeking-students/orientation-days",
    # Visa and residence permit
    "https://www.tu.berlin/en/international/getting-started-at-tu-berlin/right-of-residence/visa-and-entry",
    "https://www.tu.berlin/en/international/getting-started-at-tu-berlin/right-of-residence/residence-permit",
    "https://www.tu.berlin/en/studierendensekretariat/topics-a-z/visa-residence-permit",
    # Costs
    "https://www.tu.berlin/en/studying/organizing-your-studies/financing-your-studies",
]

robots = RobotFileParser("https://www.tu.berlin/robots.txt")
robots.read()

pages = json.loads(PAGES_FILE.read_text(encoding="utf-8"))
added = 0
for url in EXTRA_PAGES:
    if not robots.can_fetch(HEADERS["User-Agent"], url):
        print(f"  not allowed by robots.txt: {url}")
        continue
    response = requests.get(url, headers=HEADERS, timeout=30)
    time.sleep(PAUSE_SECONDS)
    if response.status_code != 200:
        print(f"  skipped (HTTP {response.status_code}): {url}")
        continue

    path = urlparse(response.url).path.strip("/").replace("/", "_")
    file = PAGE_DIR / ((path or "index") + ".html")
    file.write_text(response.text, encoding="utf-8")
    title = BeautifulSoup(response.text, "html.parser").title
    pages[url] = {
        "final_url": response.url,
        "file": str(file),
        "title": title.get_text(strip=True) if title else "",
        "linked_from": ["added by hand (crawl_extra.py)"],
    }
    added += 1
    print(f"  saved {file.name}")

PAGES_FILE.write_text(json.dumps(pages, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Added {added} pages, pages.json now has {len(pages)} pages")