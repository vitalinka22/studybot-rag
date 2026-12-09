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
    response.raise_for_status()
    time.sleep(PAUSE_SECONDS)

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