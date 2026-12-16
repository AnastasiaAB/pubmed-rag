"""Step 1: pull cardio-oncology abstracts from PubMed via NCBI E-utilities.

Run from the repository root.

  1) Count first (no download):
       python src/01_pull_data.py --count-only --start-year 2010 --end-year 2026

  2) Then fetch, once the count looks right (roughly 2,000 to 10,000):
       python src/01_pull_data.py --start-year 2015 --end-year 2026 --max-records 10000

Needs NCBI_EMAIL in the environment or in .env. NCBI_API_KEY is optional
and raises the rate limit from 3 to 10 requests per second.
"""
import argparse
import json
import os
import time
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

TOPIC = (
    "Neoplasms[MeSH Major Topic] AND "
    "Cardiovascular Diseases[MeSH Major Topic]"
)
FILTERS = "hasabstract AND english[lang]"
BATCH = 200

EMAIL = os.environ.get("NCBI_EMAIL")
API_KEY = os.environ.get("NCBI_API_KEY")
DELAY = 0.11 if API_KEY else 0.34


def build_query(start_year: int, end_year: int) -> str:
    return f"({TOPIC}) AND {FILTERS} AND {start_year}:{end_year}[dp]"


def get(endpoint: str, **params) -> requests.Response:
    """GET with the NCBI identification params and simple retry/backoff."""
    p = {"tool": "pubmed-rag", "email": EMAIL, **params}
    if API_KEY:
        p["api_key"] = API_KEY
    for attempt in range(5):
        r = requests.get(f"{BASE}/{endpoint}", params=p, timeout=60)
        if r.status_code == 200:
            time.sleep(DELAY)
            return r
        if r.status_code in (429, 500, 502, 503):
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
    r.raise_for_status()
    return r


def count(term: str) -> int:
    r = get("esearch.fcgi", db="pubmed", term=term, retmax=0, retmode="json")
    return int(r.json()["esearchresult"]["count"])


def count_only(start_year: int, end_year: int) -> None:
    total = count(build_query(start_year, end_year))
    print(f"Query: {build_query(start_year, end_year)}")
    print(f"Total matches {start_year}-{end_year}: {total}\n")
    print("Per year:")
    for y in range(start_year, end_year + 1):
        n = count(f"({TOPIC}) AND {FILTERS} AND {y}[dp]")
        print(f"  {y}: {n}")
    print(
        "\nGuide: under ~2,000 is too few (widen the years or the query); "
        "over ~10,000 should be narrowed by year."
    )


def fetch(start_year: int, end_year: int, max_records: int) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    term = build_query(start_year, end_year)

    r = get(
        "esearch.fcgi",
        db="pubmed",
        term=term,
        usehistory="y",
        retmax=0,
        sort="pub_date",
        retmode="json",
    )
    res = r.json()["esearchresult"]
    total_matches = int(res["count"])
    webenv, qkey = res["webenv"], res["querykey"]
    total = min(total_matches, max_records)
    print(f"{total_matches} matches; fetching {total}")

    for start in range(0, total, BATCH):
        f = RAW_DIR / f"pubmed_{start:06d}.xml"
        if f.exists():  # lets an interrupted run resume
            continue
        r = get(
            "efetch.fcgi",
            db="pubmed",
            query_key=qkey,
            WebEnv=webenv,
            retstart=start,
            retmax=min(BATCH, total - start),
            rettype="abstract",
            retmode="xml",
        )
        f.write_bytes(r.content)
        print(f"saved {f.name} ({min(start + BATCH, total)}/{total})")

    manifest = {
        "query": term,
        "pulled_on": date.today().isoformat(),
        "total_matches": total_matches,
        "records_fetched": total,
        "years": [start_year, end_year],
        "sort": "pub_date",
    }
    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("wrote manifest.json")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start-year", type=int, default=2015)
    ap.add_argument("--end-year", type=int, default=date.today().year)
    ap.add_argument("--max-records", type=int, default=10000)
    ap.add_argument("--count-only", action="store_true", help="print counts and exit without downloading")
    args = ap.parse_args()

    if not EMAIL:
        raise SystemExit("Set NCBI_EMAIL in your environment or .env file.")

    if args.count_only:
        count_only(args.start_year, args.end_year)
    else:
        fetch(args.start_year, args.end_year, args.max_records)


if __name__ == "__main__":
    main()
