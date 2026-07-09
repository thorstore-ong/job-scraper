import logging 
import os 
import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

AREBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID")
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY")

KEYWORDS = ["junior", "entry-level", "entry level", "graduate"]
ROLE_KEYWORDS = ["software engineer", "software developer" "developer", "engineer", "programmer",
                  "frontend", "backend", "fullstack", "back-end", "front-end", "full-stack",
                    "back end", "front end", "full stack", ".net", "python developer", 
                    "software engineering", "web developer"]
OUTPUT_DIR = Path(__file__).parent /"digests"
LOG_FILE = Path(__file__).parent / "job_scraper.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def fetch_arebeitnow_jobs() -> list[dict]:
    """Fetch jobs from arebeitnow and normalize"""
    response = requests.get(AREBEITNOW_URL, timeout=15)
    response.raise_for_status()
    raw_jobs = response.json().get("data", [])

    return [
        {
            "title": job.get("title", ""),
            "company": job.get("company", ""),
            "location": job.get("location") or "Remote/Unspecified",
            "url": job.get("url", ""),
            "tags": job.get("tags", []),
            "source": "Arebeitnow",
        }
        for job in raw_jobs
    ]

def fetch_adzuna_jobs(pages: int = 3) -> list[dict]:
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        logging.warning("Adzuna credentials missing")
        return []
    
    jobs = []
    for page in range(1, pages + 1):
        url = f"https://api.adzuna.com/v1/api/jobs/za/search/{page}"
        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "what": "junior developer",
            "what_or": "graduate entry-level software engineer",
            "category": "it-jobs",
            "results_per_page": 50,
            "content-type": "application/json",
        }
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        results = response.json().get("results", [])
        if not results:
            break

        for job in results:
            jobs.append({
                "title": job.get("title", ""),
                "company": job.get("company", {}).get("display_name", "Unknown"),
                "location": job.get("location", {}).get("display_name", "South Africa"),
                "url": job.get("redirect_url", ""),
                "tags": [],
                "source": "Adzuna (ZA)",
            })
    return jobs

def is_junior_role(job: dict) -> bool:
    """Check the title/tags for BOTH a junior-level keyword AND a
    software-engineering role keyword."""
    title = job.get("title", "").lower()
    tags = " ".join(job.get("tags", [])).lower()
    haystack = f"{title} {tags}"

    has_level = any(keyword in haystack for keyword in KEYWORDS)
    has_role = any(keyword in haystack for keyword in ROLE_KEYWORDS)
    return has_level and has_role

def deduplicate(jobs: list[dict]) -> list[dict]:
    """Drop duplicate postings by url"""
    seen_urls = set()
    unique_jobs = []
    for job in jobs:
        url = job.get("url")
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique_jobs.append(job)
    return unique_jobs

def format_digest(jobs: list[dict]) -> str:
    """Turn jobs into readable digest string"""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"Junior Software Engineering Job Digest - {today}", "=" * 40, ""]

    if not jobs:
        lines.append("No new jobs found today.")
        return "\n".join(lines)
    
    for job in jobs:
        lines.append(f"• [{job['source']}] {job['title']} at {job['company']}")
        lines.append(f" Location: {job['location']}")
        lines.append(f" Apply here: {job['url']}")
        lines.append("")

    return "\n".join(lines)

def send_email(subject: str, body: str):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"]=os.environ["EMAIL_ADDRESS"]
    msg["To"]=os.environ["EMAIL_TO"]
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(os.environ["EMAIL_ADDRESS"], os.environ["EMAIL_APP_PASSWORD"])
        smtp.send_message(msg)



def main():
    logging.info("Starting job scraping process")
    try:
        arebeitnow_jobs = [j for j in fetch_arebeitnow_jobs() if is_junior_role(j)]
        adzuna_jobs = fetch_adzuna_jobs()
        all_jobs = deduplicate(arebeitnow_jobs + adzuna_jobs)
        digest_text = format_digest(all_jobs)

        OUTPUT_DIR.mkdir(exist_ok=True)
        filename = OUTPUT_DIR / f"digest_{datetime.now().strftime('%Y-%m-%d')}.txt"
        filename.write_text(digest_text, encoding="utf-8")

        print(digest_text)
        logging.info( 
            f"Arbeitnow: {len(arebeitnow_jobs)}, Adzuna: {len(adzuna_jobs)}, "
            f"Total after dedup: {len(all_jobs)}. Saved to {filename}")
        
        send_email(f"Junior Software Engineering Job Digest - {datetime.now().strftime('%Y-%m-%d')}", digest_text)
        logging.info("Email sent successfully")
        
    except requests.RequestException as e:
        logging.error(f"API request failed: {e}")
        print(f"Error fetching jobs: {e}")
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        raise


if __name__ == "__main__":
    main()
