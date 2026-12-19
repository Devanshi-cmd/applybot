"""LinkedIn job search scraper: logged out and read-only.

Reads LinkedIn's public guest search results (the same endpoint its own
logged-out search page loads cards from). No login, no applying.
Returns job dicts in the same shape as scrapers/internshala.py.
"""
import random
import re
import time

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15",
]

PAGE_SIZE = 25                 # LinkedIn returns up to 25 cards per request
MAX_PAGES = 1                 # so at most 50 jobs (1 requests) per query
MIN_DELAY, MAX_DELAY = 3, 7    # random pause in seconds after every request

# LinkedIn's experience-level filter: 1 = internship, 2 = entry level
EXPERIENCE = {"internship": "1", "job": "2"}


class LinkedInBlocked(Exception):
    """LinkedIn answered 999 or 429: stop all LinkedIn requests for this run."""


def text_of(tag):
    return tag.get_text(strip=True) if tag else ""


def fetch_page(query, job_type, start):
    params = {
        "keywords": f"{query} intern" if job_type == "internship" else query,        "location": "India",
        "f_E": EXPERIENCE.get(job_type, "2"),
        "f_TPR": "r604800",    # posted in the last 7 days
        "start": start,
    }
    headers = {"User-Agent": random.choice(USER_AGENTS)}
    response = requests.get(SEARCH_URL, params=params, headers=headers, timeout=15)

    if response.status_code in (999, 429):
        raise LinkedInBlocked(f"LinkedIn returned {response.status_code} for '{query}'")
    if response.status_code != 200:
        raise Exception(f"Error {response.status_code} while fetching LinkedIn for '{query}'")
    return response.text


def parse_cards(html, job_type):
    jobs = []
    soup = BeautifulSoup(html, "html.parser")

    # A card is either a <div> holding a link, or an <a> that is the link itself
    for card in soup.find_all(class_="base-search-card"):
        if card.name == "a":
            link_tag = card
        else:
            link_tag = card.find("a", class_="base-card__full-link")
        title = text_of(card.find("h3", class_="base-search-card__title"))
        if link_tag is None or not title:
            continue

        link = link_tag.get("href", "").split("?")[0]   # drop tracking parameters

        # ID from data-entity-urn ("urn:li:jobPosting:4012345678"), else from the link
        job_id = card.get("data-entity-urn", "").split(":")[-1]
        if not job_id:
            match = re.search(r"-(\d+)$", link)
            job_id = match.group(1) if match else ""
        if not job_id:
            continue

        location = text_of(card.find("span", class_="job-search-card__location"))
        jobs.append({
            "id": job_id,
            "source": "linkedin",
            "title": title,
            "company": text_of(card.find("h4", class_="base-search-card__subtitle")),
            "location": [location] if location else [],
            "stipend": text_of(card.find("span", class_="job-search-card__salary-info")),
            "link": link,
            "type": job_type,
            "skills": [],    # LinkedIn's search cards don't list skills
        })
    return jobs


def scrape_linkedin(query, job_type):
    jobs = []
    start = 0
    for page in range(MAX_PAGES):
        page_jobs = parse_cards(fetch_page(query, job_type, start), job_type)
        if not page_jobs:
            break
        jobs.extend(page_jobs)
        start += len(page_jobs)
        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))
    return jobs


if __name__ == "__main__":
    results = scrape_linkedin("machine learning", "internship")
    print("Found:", len(results))
    for job in results[:3]:
        print(job)