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
  not seasonally adjusted. ONS publishes this as an xlsx; the exact sheet
  layout has not been checked yet, so this CSV is our transcription target.

Every fixture title says SYNTHETIC so nobody mistakes it for ONS output.
Real CDIDs are only used where the series code is well established (AP2Y);
industry series use placeholder codes (FXV..) until the real codes are
confirmed against the live dataset. See DATA_SOURCES.md.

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


# Industry series: code, SIC 2007 section, label, 2018 level (thousands), cycle sensitivity
INDUSTRIES = [
    ("FXV01", "C", "Manufacturing", 62.0, 0.9),
    ("FXV02", "G", "Wholesale and retail trade", 120.0, 1.1),
    ("FXV03", "I", "Accommodation and food services", 85.0, 1.8),
    ("FXV04", "J", "Information and communication", 55.0, 1.2),
    ("FXV05", "M", "Professional, scientific and technical", 78.0, 1.0),
    ("FXV06", "Q", "Human health and social work", 135.0, 0.6),
]

REGIONS = [
    ("London", 1.15),
    ("South East", 1.0),
    ("North West", 0.95),
    ("West Midlands", 1.05),
    ("Scotland", 0.85),
    ("Wales", 0.9),
]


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
        start = MONTHS[(m - 3) % 12]
        rows.append([f"{y} {start}-{MONTHS[m - 1]}", f"{v:.0f}"])
    return rows


def write_ons_json(path: Path, title: str, cdid: str, unit: str,
                   monthly: dict[tuple[int, int], float]) -> None:
    years, quarters, months = [], [], []
    for row_label, value in ons_rows(monthly):
        if len(row_label) == 4:
            years.append({"date": row_label, "label": row_label, "value": value, "year": row_label})
        elif " Q" in row_label:
            quarters.append({"date": row_label, "label": row_label, "value": value,
                             "quarter": row_label[-2:], "year": row_label[:4]})
        else:
            y, window = row_label.split(" ")
            end = MONTHS.index(window[-3:]) + 1
            mid_y, mid_m = (int(y), end - 1) if end > 1 else (int(y) - 1, 12)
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
            series[(y, m)] = max(5.0, base * mult * (1 + rng.gauss(0, 0.012)))
        industry_monthly[code] = series

    # Total = named industries plus an "all other industries" remainder.
    total = {}
    for y, m in month_range(FIRST_MONTH, LAST_MONTH):
        t = (y - 2018) + (m - 1) / 12
        other = 300.0 * market_shape(t) * (1 + rng.gauss(0, 0.01))
        total[(y, m)] = other + sum(s[(y, m)] for s in industry_monthly.values())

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
        w.writerow(["Month"] + [r for r, _ in REGIONS])
        for y, m in advert_months:
            t = (y - 2018) + (m - 1) / 12
            seasonal = 1 + 0.08 * math.cos(2 * math.pi * (m - 3) / 12)   # spring high, autumn/winter low
            if m == 12:
                seasonal *= 0.75
            row = [f"{y}-{m:02d}"]
            for region, sens in REGIONS:
                v = region_base[region] * (1 + sens * (market_shape(t) - 1)) * seasonal * (1 + rng.gauss(0, 0.02))
                row.append(str(int(round(v / 5) * 5)))
            w.writerow(row)

    print(f"Wrote fixtures to {OUT}")


if __name__ == "__main__":
    main()
