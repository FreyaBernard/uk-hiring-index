"""Load source files into the DuckDB warehouse, untouched apart from reshaping.

Parsing of period labels, units and dates is left to the dbt staging models so
that every rule lives in SQL and is covered by dbt tests. This step only:

* reads each ONS time series file, in either format ONS serves:
    - ``ons_timeseries_<CDID>.json``: the ``<series uri>/data`` JSON endpoint
      (confirmed working Nov 2026, see DATA_SOURCES.md), or
    - ``ons_timeseries_<CDID>.csv``: the "download CSV" generator output
      (quoted metadata block, then annual/quarterly/monthly rows),
* reads the wide monthly online-adverts table (one column per region) from
  either the ONS Textkernel workbook (sheet "1.Region NSA") or a CSV with the
  same layout, and melts it to long form,
* writes three tables in the ``raw`` schema, replacing them on every run.

Usage:
    python -m pipeline.ingest                 # use data/fixtures (default)
    python -m pipeline.ingest --source raw    # use real downloads in data/raw
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "warehouse" / "hiring_index.duckdb"
SOURCE_DIRS = {"fixtures": ROOT / "data" / "fixtures", "raw": ROOT / "data" / "raw"}

# A row is an observation once its first cell looks like a period: 2024, 2024 Q3,
# 2024 SEP or 2024 JUL-SEP. Everything before the first such row is metadata.
PERIOD_RE = re.compile(r"^\d{4}( Q[1-4]| [A-Z]{3}(-[A-Z]{3})?)?$")

# Header cell that marks the start of the online-adverts table.
ADVERTS_PERIOD_HEADERS = {"date", "month", "period", "time period"}


def read_ons_timeseries_csv(path: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    meta: dict[str, str] = {}
    obs: list[tuple[str, str]] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.reader(fh):
            if not row:
                continue
            key = row[0].strip()
            value = row[1].strip() if len(row) > 1 else ""
            if PERIOD_RE.match(key):
                obs.append((key, value))
            elif not obs:
                meta[key] = value
            else:
                raise ValueError(f"{path.name}: unexpected non-period row after data started: {row!r}")
    if "CDID" not in meta:
        raise ValueError(f"{path.name}: no CDID in metadata block; is this an ONS time series CSV?")
    return meta, obs


def read_ons_timeseries_json(path: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Read the ONS ``/data`` JSON for one series.

    Monthly records carry both ``date`` (e.g. "2026 SEP") and ``label``
    (e.g. "2026 AUG-OCT"). For rolling three-month series ``date`` is the
    MIDDLE month of the window, so we keep ``label`` and let dbt date the
    observation by the window's last month, matching how ONS describes it.
    """
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    desc = doc.get("description", {})
    meta = {
        "CDID": desc.get("cdid"),
        "Title": desc.get("title"),
        "Source dataset ID": desc.get("datasetId"),
        "Unit": desc.get("unit"),
        "Release date": desc.get("releaseDate"),
        "Next release": desc.get("nextRelease"),
        "Important notes": "; ".join(n for n in (doc.get("notes") or []) if isinstance(n, str)),
    }
    if not meta["CDID"]:
        raise ValueError(f"{path.name}: no description.cdid; is this an ONS /data JSON response?")
    obs: list[tuple[str, str]] = []
    for key in ("years", "quarters", "months"):
        for rec in doc.get(key) or []:
            label = (rec.get("label") or rec.get("date") or "").strip().upper()
            if not PERIOD_RE.match(label):
                raise ValueError(f"{path.name}: unrecognised period label {label!r} in {key}")
            obs.append((label, str(rec.get("value", "")).strip()))
    return meta, obs


def read_ons_timeseries(path: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    if path.suffix.lower() == ".json":
        return read_ons_timeseries_json(path)
    return read_ons_timeseries_csv(path)


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _xlsx_rows(path: Path, sheet_hint: str = "region") -> list[list[str]]:
    import openpyxl  # only needed for real downloads

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = [ws for ws in wb.worksheets if sheet_hint in ws.title.lower()]
        if len(sheets) != 1:
            raise ValueError(f"{path.name}: expected one sheet containing {sheet_hint!r}, "
                             f"found {[ws.title for ws in wb.worksheets]}")
        return [[_cell_text(c) for c in row] for row in sheets[0].iter_rows(values_only=True)]
    finally:
        wb.close()


def read_online_adverts(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".xlsx":
        rows = _xlsx_rows(path)
    else:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.reader(fh))
    try:
        header_idx = next(
            i for i, r in enumerate(rows) if r and r[0].strip().lower() in ADVERTS_PERIOD_HEADERS
        )
    except StopIteration:
        raise ValueError(f"{path.name}: no header row starting with one of {sorted(ADVERTS_PERIOD_HEADERS)}")
    header = [h.strip() for h in rows[header_idx]]
    keep = [i for i, h in enumerate(header) if h]          # drop blank trailing columns
    header = [header[i] for i in keep]
    period_col = header[0]
    body = [[r[i] if i < len(r) else "" for i in keep] for r in rows[header_idx + 1 :] if r and r[0].strip()]
    wide = pd.DataFrame(body, columns=header)
    long = wide.melt(id_vars=period_col, var_name="region", value_name="value_text")
    long = long.rename(columns={period_col: "period_text"})
    long["source_file"] = path.name
    return long


def ingest(source: str | Path = "fixtures", db_path: Path = DEFAULT_DB) -> dict[str, int]:
    """Load one source set. ``source`` is "fixtures", "raw" or a directory path (used by tests)."""
    if isinstance(source, Path):
        src, source = source, "custom"
    else:
        src = SOURCE_DIRS[source]
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)

    meta_rows, obs_rows = [], []
    files = sorted(src.glob("ons_timeseries_*.csv")) + sorted(src.glob("ons_timeseries_*.json"))
    for path in files:
        meta, obs = read_ons_timeseries(path)
        meta_rows.append(
            {
                "cdid": meta["CDID"],
                "title": meta.get("Title"),
                "source_dataset_id": meta.get("Source dataset ID"),
                "unit": meta.get("Unit"),
                "release_date_text": meta.get("Release date"),
                "next_release_text": meta.get("Next release"),
                "important_notes": meta.get("Important notes"),
                "source_file": path.name,
            }
        )
        obs_rows += [
            {"cdid": meta["CDID"], "period_label": p, "value_text": v, "source_file": path.name}
            for p, v in obs
        ]

    if not meta_rows:
        raise SystemExit(f"No ons_timeseries_* files found in {src}")

    advert_files = sorted(src.glob("online_job_adverts_*.csv")) + sorted(src.glob("online_job_adverts_*.xlsx"))
    adverts = (
        pd.concat([read_online_adverts(p) for p in advert_files], ignore_index=True)
        if advert_files
        else pd.DataFrame(columns=["period_text", "region", "value_text", "source_file"])
    )

    meta_df = pd.DataFrame(meta_rows)
    obs_df = pd.DataFrame(obs_rows)
    for df in (meta_df, obs_df, adverts):
        df["loaded_at"] = loaded_at
        df["source_set"] = source

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("create schema if not exists raw")
        for name, df in {
            "ons_timeseries_metadata": meta_df,
            "ons_timeseries_observations": obs_df,
            "online_adverts_monthly": adverts,
        }.items():
            con.register("incoming", df)
            con.execute(f"create or replace table raw.{name} as select * from incoming")
            con.unregister("incoming")
    finally:
        con.close()

    return {"series": len(meta_df), "observations": len(obs_df), "advert_rows": len(adverts)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=sorted(SOURCE_DIRS), default="fixtures")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    counts = ingest(args.source, args.db)
    print(f"Ingested from {args.source}: {counts}")


if __name__ == "__main__":
    main()
