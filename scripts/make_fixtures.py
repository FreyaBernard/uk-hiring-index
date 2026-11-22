"""Write the small synthetic fixtures the pipeline is developed and tested against.

The numbers are made up. The *layout* copies the files we expect to ingest:

* The ONS time series ``/data`` JSON endpoint (used for AP2Y): a
  ``description`` block plus ``years``, ``quarters`` and ``months`` arrays.
  Monthly records have ``date`` = middle month and ``label`` = the window,
  e.g. date "2026 SEP", label "2026 AUG-OCT".
* ONS time series CSVs (used for the industry series), as served by the
  "download CSV" link: eight quoted metadata rows, then annual, quarterly and
  monthly rows in one two-column table.
* A wide monthly table of Textkernel *new* online job adverts by region:
  one period column, one column per region, counts rounded to the nearest 5,
  not seasonally adjusted, with the same columns as sheet "1.Region NSA" of the
  ONS workbook (including Total UK, England and Unknown) and the suppressed
  March 2026 shown as "[x]", as ONS does.

Every fixture title says SYNTHETIC so nobody mistakes it for ONS output. The
series codes (CDIDs), column names and labelling rules are the real ones,
checked against the November 2026 ONS downloads; only the numbers are made up.

Run:  python scripts/make_fixtures.py
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "fixtures"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

FIRST_MONTH = (2018, 1)   # first rolling 3-month period ends Jan 2018
LAST_MONTH = (2026, 10)   # latest Vacancy Survey period: Aug-Oct 2026 (released 17 Nov 2026)
LAST_ADVERT_MONTH = (2026, 9)  # Textkernel adverts run about a month behind


def month_range(first: tuple[int, int], last: tuple[int, int]):
    y, m = first
    while (y, m) <= last:
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def market_shape(t: float) -> float:
    """A rough, invented market cycle: flat, Covid trough, 2022 peak, cooling.

    t is years since Jan 2018. Returns a multiplier around 1.0.
    """
    level = 1.0
    level -= 0.55 * math.exp(-((t - 2.35) / 0.22) ** 2)      # spring 2020 collapse
    level += 0.62 * math.exp(-((t - 4.4) / 0.75) ** 2)       # 2022 boom
    level -= 0.10 * max(0.0, t - 5.5) / 3.0                  # slow cooling from mid-2023
    return level


# Industry series: real CDID, SIC 2007 section, label, invented 2018 level (thousands), cycle sensitivity.
# B, D and E are deliberately tiny, like the real ones, so rounding to 0 gets exercised.
INDUSTRIES = [
    ("JP9H", "B", "Mining and quarrying", 1.5, 0.5),
    ("JP9I", "C", "Manufacturing", 62.0, 0.9),
    ("JP9J", "D", "Electricity, gas, steam and air conditioning", 3.0, 0.5),
    ("JP9K", "E", "Water supply, sewerage and waste", 3.5, 0.5),
    ("JP9L", "F", "Construction", 28.0, 0.9),
    ("JP9M", "G", "Wholesale and retail trade", 120.0, 1.1),
    ("JP9N", "H", "Transport and storage", 35.0, 1.2),
    ("JP9O", "I", "Accommodation and food services", 85.0, 1.8),
    ("JP9P", "J", "Information and communication", 55.0, 1.2),
    ("JP9Q", "K", "Financial and insurance", 32.0, 0.8),
    ("JP9R", "L", "Real estate", 11.0, 0.8),
    ("JP9S", "M", "Professional, scientific and technical", 78.0, 1.0),
    ("JP9T", "N", "Administrative and support services", 50.0, 1.1),
    ("JP9U", "O", "Public administration and defence", 22.0, 0.4),
    ("JP9V", "P", "Education", 48.0, 0.5),
    ("JP9W", "Q", "Human health and social work", 135.0, 0.6),
    ("JP9X", "R", "Arts, entertainment and recreation", 20.0, 1.5),
    ("JP9Y", "S", "Other service activities", 20.0, 1.0),
]

# Column order as in the ONS workbook; only some regions, plus the aggregate and unknown columns.
REGIONS = [
    ("London", 1.15),
    ("North West", 0.95),
    ("South East", 1.0),
    ("West Midlands", 1.05),
    ("Scotland", 0.85),
    ("Wales", 0.9),
]
SUPPRESSED_ADVERT_MONTH = (2026, 3)


def ons_header(title: str, cdid: str, unit: str) -> list[list[str]]:
    return [
        ["Title", title],
        ["CDID", cdid],
        ["Source dataset ID", "FIXTURE"],
        ["PreUnit", ""],
        ["Unit", unit],
        ["Release date", "17-11-2026"],
        ["Next release", "15 December 2026"],
        ["Important notes", "Synthetic fixture for pipeline development. Not ONS data."],
    ]


def ons_rows(monthly: dict[tuple[int, int], float]) -> list[list[str]]:
    """Annual and quarterly rows first, then monthly rows, as in the real files."""
    rows: list[list[str]] = []
    years = sorted({y for y, _ in monthly})
    for y in years:
        vals = [v for (yy, _), v in monthly.items() if yy == y]
        if len(vals) == 12:
            rows.append([str(y), f"{sum(vals) / 12:.0f}"])
    for y in years:
        for q in range(1, 5):
            end = (y, q * 3)
            if end in monthly:
                rows.append([f"{y} Q{q}", f"{monthly[end]:.0f}"])
    for (y, m), v in sorted(monthly.items()):
        # A window is labelled with the year of its FIRST month: Nov 2025-Jan 2026 is "2025 NOV-JAN".
        start_m = (m - 3) % 12 + 1
        start_y = y if start_m <= m else y - 1
        rows.append([f"{start_y} {MONTHS[start_m - 1]}-{MONTHS[m - 1]}", f"{v:.0f}"])
    return rows


def write_ons_json(path: Path, title: str, cdid: str, unit: str,
                   monthly: dict[tuple[int, int], float]) -> None:
    years, quarters, months = [], [], []
    ends = iter(sorted(monthly))   # monthly rows come out of ons_rows in this order
    for row_label, value in ons_rows(monthly):
        if len(row_label) == 4:
            years.append({"date": row_label, "label": row_label, "value": value, "year": row_label})
        elif " Q" in row_label:
            quarters.append({"date": row_label, "label": row_label, "value": value,
                             "quarter": row_label[-2:], "year": row_label[:4]})
        else:
            end_y, end_m = next(ends)
            # ONS's "date" for a rolling window is its MIDDLE month.
            mid_y, mid_m = (end_y, end_m - 1) if end_m > 1 else (end_y - 1, 12)
            months.append({"date": f"{mid_y} {MONTHS[mid_m - 1]}", "label": row_label, "value": value,
                           "month": MONTHS[mid_m - 1].title(), "year": str(mid_y)})
    doc = {
        "description": {
            "cdid": cdid, "title": title, "datasetId": "FIXTURE", "unit": unit,
            "releaseDate": "2026-11-17T00:00:00.000Z", "nextRelease": "15 December 2026",
        },
        "notes": ["Synthetic fixture for pipeline development. Not ONS data."],
        "years": years, "quarters": quarters, "months": months,
    }
    path.write_text(json.dumps(doc, indent=1), encoding="utf-8")


def write_ons_csv(path: Path, header: list[list[str]], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, quoting=csv.QUOTE_ALL)
        w.writerows(header)
        w.writerows(rows)


def main() -> None:
    rng = random.Random(20261122)
    OUT.mkdir(parents=True, exist_ok=True)

    industry_monthly: dict[str, dict[tuple[int, int], float]] = {}
    for code, _sic, _label, base, sens in INDUSTRIES:
        series = {}
        for y, m in month_range(FIRST_MONTH, LAST_MONTH):
            t = (y - 2018) + (m - 1) / 12
            mult = 1 + sens * (market_shape(t) - 1)
            series[(y, m)] = max(0.0, base * mult * (1 + rng.gauss(0, 0.012)))
        industry_monthly[code] = series

    # Total = sum of the 18 sections (B-S), as for the real AP2Y.
    total = {ym: sum(s[ym] for s in industry_monthly.values()) for ym in month_range(FIRST_MONTH, LAST_MONTH)}

    write_ons_json(OUT / "ons_timeseries_AP2Y.json",
                   "SYNTHETIC: UK Job Vacancies (thousands) - Total", "AP2Y", "Thousands", total)
    for code, sic, label, _base, _sens in INDUSTRIES:
        write_ons_csv(
            OUT / f"ons_timeseries_{code}.csv",
            ons_header(f"SYNTHETIC: Vacancies (thousands) - {sic}: {label}", code, "Thousands"),
            ons_rows(industry_monthly[code]),
        )

    # Monthly NEW online job adverts by region (counts, nearest 5, not seasonally adjusted).
    region_base = {"London": 160_000, "South East": 120_000, "North West": 85_000,
                   "West Midlands": 65_000, "Scotland": 55_000, "Wales": 28_000}
    advert_months = list(month_range(FIRST_MONTH, LAST_ADVERT_MONTH))
    with (OUT / "online_job_adverts_by_region.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["SYNTHETIC fixture: new online job adverts by region, monthly counts, "
                    "not seasonally adjusted. Not ONS or Textkernel data."])
        w.writerow(["Month", "Total UK"] + [r for r, _ in REGIONS] + ["England", "Unknown"])
        for y, m in advert_months:
            t = (y - 2018) + (m - 1) / 12
            seasonal = 1 + 0.08 * math.cos(2 * math.pi * (m - 3) / 12)   # spring high, autumn/winter low
            if m == 12:
                seasonal *= 0.75
            vals = []
            for region, sens in REGIONS:
                v = region_base[region] * (1 + sens * (market_shape(t) - 1)) * seasonal * (1 + rng.gauss(0, 0.02))
                vals.append(int(round(v / 5) * 5))
            england = sum(v for (r, _), v in zip(REGIONS, vals) if r not in ("Scotland", "Wales"))
            unknown = int(round(0.005 * sum(vals) / 5) * 5)
            out = [sum(vals) + unknown] + vals + [england, unknown]
            if (y, m) == SUPPRESSED_ADVERT_MONTH:
                out = ["[x]"] * len(out)
            w.writerow([f"{y}-{m:02d}-01"] + [str(v) for v in out])

    print(f"Wrote fixtures to {OUT}")


if __name__ == "__main__":
    main()
