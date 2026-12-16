"""Step 1: pull cardio-oncology abstracts from PubMed via NCBI E-utilities.

Run from the repository root.

  1) Count first (no download):
       python src/01_pull_data.py --count-only --start-year 2024 --end-year 2026

  2) Then fetch:
       python src/01_pull_data.py --start-year 2024 --end-year 2026

The pull is done one year at a time, because PubMed will not return more than
~10,000 records from a single search. A year with more than that is split by
month automatically.

Needs NCBI_EMAIL (your real address) in the environment or in .env.
NCBI_API_KEY is optional and raises the rate limit from 3 to 10 requests/second.
"""
import argparse
import calendar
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
PUBMED_CAP = 9999  # max records retrievable from one search

EMAIL = os.environ.get("NCBI_EMAIL")
API_KEY = os.environ.get("NCBI_API_KEY")
DELAY = 0.11 if API_KEY else 0.34


def build_query(date_range: str) -> str:
    """date_range like '2024' or '2024/03/01:2024/03/31'."""
    return f"({TOPIC}) AND {FILTERS} AND {date_range}[dp]"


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


def windows_for_year(year: int):
    """Yield (label, date_range, count) windows that each fit under the cap."""
    n = count(build_query(str(year)))
    if n <= PUBMED_CAP:
        yield str(year), str(year), n
        return
    for m in range(1, 13):
        last = calendar.monthrange(year, m)[1]
        rng = f"{year}/{m:02d}/01:{year}/{m:02d}/{last}"
        yield f"{year}-{m:02d}", rng, count(build_query(rng))


def count_only(start_year: int, end_year: int) -> None:
    total = 0
    print("Per year:")
    for y in range(start_year, end_year + 1):
        n = count(build_query(str(y)))
        total += n
        print(f"  {y}: {n}")
    print(f"\nTotal {start_year}-{end_year}: {total}")
    print("Guide: under ~2,000 is too few; over ~15,000 consider narrowing the years.")


def fetch_window(label: str, date_range: str, n: int) -> None:
    r = get(
        "esearch.fcgi",
        db="pubmed",
        term=build_query(date_range),
        usehistory="y",
        retmax=0,
        sort="pub_date",
        retmode="json",
    )
    res = r.json()["esearchresult"]
    webenv, qkey = res["webenv"], res["querykey"]
    for start in range(0, n, BATCH):
        f = RAW_DIR / f"pubmed_{label}_{start:05d}.xml"
        if f.exists():  # lets an interrupted run resume
            continue
        r = get(
            "efetch.fcgi",
            db="pubmed",
            query_key=qkey,
            WebEnv=webenv,
            retstart=start,
            retmax=min(BATCH, n - start),
            rettype="abstract",
            retmode="xml",
        )
        f.write_bytes(r.content)
        print(f"  saved {f.name} ({min(start + BATCH, n)}/{n})")


def fetch(start_year: int, end_year: int) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest_windows = []
    total = 0
    for y in range(start_year, end_year + 1):
        for label, rng, n in windows_for_year(y):
            print(f"{label}: {n} records")
            fetch_window(label, rng, n)
            manifest_windows.append({"window": label, "date_range": rng, "records": n})
            total += n

    manifest = {
        "query_template": build_query("<date_range>"),
        "pulled_on": date.today().isoformat(),
        "years": [start_year, end_year],
        "total_records": total,
        "windows": manifest_windows,
        "sort": "pub_date",
    }
    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nDone: {total} records. Wrote manifest.json")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--start-year", type=int, default=2024)
    ap.add_argument("--end-year", type=int, default=date.today().year)
    ap.add_argument("--count-only", action="store_true", help="print counts and exit")
    args = ap.parse_args()

    if not EMAIL or EMAIL == "you@example.com":
        raise SystemExit("Set NCBI_EMAIL to your real email in your environment or .env file.")

    if args.count_only:
        count_only(args.start_year, args.end_year)
    else:
        fetch(args.start_year, args.end_year)


if __name__ == "__main__":
    main()
