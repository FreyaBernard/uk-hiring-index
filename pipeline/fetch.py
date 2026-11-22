"""Download the latest real source files into data/raw/.

    python -m pipeline.fetch            # download everything
    python -m pipeline.fetch --dry-run  # list what would be fetched

What it fetches:

* one ONS ``/data`` JSON file per series in ``dbt/seeds/series_registry.csv``
  (about 100 KB each). URIs are looked up with the ONS v1 search API, using
  the copy in the LMS dataset.
* the current Textkernel new online job adverts workbook (about 0.4 MB). The
  file name changes with each release, so the link is read from the dataset
  page.

It sends an identifying User-Agent and paces requests well under the ONS
limits (120 requests per 10 s, 200 per minute; https://developer.ons.gov.uk/bots/).
No API key is needed or used.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REGISTRY = ROOT / "dbt" / "seeds" / "series_registry.csv"

ONS = "https://www.ons.gov.uk"
SEARCH = "https://api.beta.ons.gov.uk/v1/search"
TEXTKERNEL_PAGE = f"{ONS}/economy/economicoutputandproductivity/output/datasets/textkernelnewonlinejobadverts"
HEADERS = {"User-Agent": "uk-hiring-index-pipeline/0.1 (open-data research script)"}
PAUSE_S = 0.6


def get(url: str, **kwargs) -> requests.Response:
    for attempt in range(4):
        r = requests.get(url, headers=HEADERS, timeout=60, **kwargs)
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", "30"))
            print(f"  rate limited, waiting {wait}s")
            time.sleep(wait)
            continue
        r.raise_for_status()
        time.sleep(PAUSE_S)
        return r
    raise RuntimeError(f"Gave up on {url} after repeated 429s")


def series_uri(cdid: str, dataset: str = "LMS") -> str:
    items = get(SEARCH, params={"content_type": "timeseries", "cdids": cdid}).json().get("items", [])
    for it in items:
        if it.get("cdid", "").upper() == cdid.upper() and it.get("dataset_id", "").upper() == dataset:
            return it["uri"]
    raise LookupError(f"No {dataset} time series found for CDID {cdid}")


def textkernel_url() -> str:
    html = get(TEXTKERNEL_PAGE).text
    links = re.findall(r'href="(/file\?uri=[^"]+\.xlsx)"', html)
    if not links:
        raise LookupError(f"No .xlsx link found on {TEXTKERNEL_PAGE}")
    return ONS + links[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)

    with REGISTRY.open(newline="", encoding="utf-8") as fh:
        cdids = [row["cdid"] for row in csv.DictReader(fh)]

    for cdid in cdids:
        uri = series_uri(cdid)
        out = RAW / f"ons_timeseries_{cdid}.json"
        print(f"{cdid}: {ONS}{uri}/data -> {out.name}")
        if args.dry_run:
            continue
        doc = get(f"{ONS}{uri}/data").json()
        if doc.get("description", {}).get("cdid", "").upper() != cdid.upper():
            raise ValueError(f"{cdid}: response is for a different series")
        out.write_text(json.dumps(doc), encoding="utf-8")

    url = textkernel_url()
    out = RAW / "online_job_adverts_textkernel.xlsx"
    print(f"Textkernel: {url} -> {out.name}")
    if not args.dry_run:
        r = get(url)
        if not r.content.startswith(b"PK"):
            raise ValueError("Textkernel download is not an xlsx file")
        out.write_bytes(r.content)
        (RAW / "online_job_adverts_textkernel.source.txt").write_text(url + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
