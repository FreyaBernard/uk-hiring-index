"""Tests for the Python ingest step and for the dbt tests themselves.

The second group deliberately breaks a copy of the fixtures and checks that
`dbt build` fails: a test suite that can't fail isn't protecting anything.
"""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from pipeline.ingest import PERIOD_RE, ingest, read_online_adverts, read_ons_timeseries

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "fixtures"
DBT_DIR = ROOT / "dbt"


@pytest.mark.parametrize("label", ["2024", "2024 Q3", "2024 SEP", "2024 JUL-SEP", "2025 NOV-JAN"])
def test_period_regex_accepts_ons_labels(label):
    assert PERIOD_RE.match(label)


@pytest.mark.parametrize("label", ["Title", "CDID", "2024-09", "Sep 2024", "2024 Sept"])
def test_period_regex_rejects_other_rows(label):
    assert not PERIOD_RE.match(label)


def test_read_ons_csv_splits_metadata_and_observations():
    meta, obs = read_ons_timeseries(FIXTURES / "ons_timeseries_JP9I.csv")
    assert meta["CDID"] == "JP9I"
    assert meta["Unit"] == "Thousands"
    assert obs[0][0] == "2018"
    assert obs[-1][0] == "2026 AUG-OCT"
    # Windows crossing a year end carry the year of their FIRST month, as ONS does.
    labels = [p for p, _ in obs]
    assert labels.index("2025 NOV-JAN") == labels.index("2025 OCT-DEC") + 1


def test_read_ons_json_keeps_window_label_not_middle_month():
    meta, obs = read_ons_timeseries(FIXTURES / "ons_timeseries_AP2Y.json")
    assert meta["CDID"] == "AP2Y"
    assert meta["Release date"].startswith("2026-11-17")
    # The JSON "date" for this record is "2026 SEP" (middle month); we must keep the label.
    assert obs[-1][0] == "2026 AUG-OCT"


def test_ingest_writes_raw_tables(tmp_path):
    db = tmp_path / "t.duckdb"
    counts = ingest(FIXTURES, db)
    assert counts["series"] == 19
    with duckdb.connect(str(db), read_only=True) as con:
        n = con.execute("select count(distinct region) from raw.online_adverts_monthly").fetchone()[0]
    assert n == 9   # 6 regions + Total UK + England + Unknown


def test_read_online_adverts_from_xlsx_like_ons(tmp_path):
    """The ONS workbook has title rows, then a 'Month' header, real dates and '[x]' markers."""
    import datetime as dt

    import openpyxl

    wb = openpyxl.Workbook()
    wb.active.title = "Cover"
    ws = wb.create_sheet("1.Region NSA")
    ws.append(["Table 1: New online job adverts in the UK, split by region, non-seasonally adjusted"])
    ws.append(["This worksheet contains one table."])
    ws.append(["Month", "Total UK", "London", "Unknown", None])
    ws.append([dt.datetime(2026, 2, 1), 700000, 120000, 1500, None])
    ws.append([dt.datetime(2026, 3, 1), "[x]", "[x]", "[x]", None])
    path = tmp_path / "online_job_adverts_test.xlsx"
    wb.save(path)

    df = read_online_adverts(path)
    assert sorted(df.region.unique()) == ["London", "Total UK", "Unknown"]
    assert set(df.period_text) == {"2026-02-01", "2026-03-01"}
    assert df.loc[(df.region == "London") & (df.period_text == "2026-02-01"), "value_text"].item() == "120000"
    assert set(df.loc[df.period_text == "2026-03-01", "value_text"]) == {"[x]"}


# ---- dbt tests must catch broken inputs -------------------------------------

def _dbt_build(src_dir: Path, db: Path) -> subprocess.CompletedProcess:
    ingest(src_dir, db)
    dbt = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    env = {**os.environ, "HIRING_INDEX_DB": str(db), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [str(dbt), "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),
         "--target-path", str(db.parent / "target"), "--log-path", str(db.parent / "logs")],
        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _copy_fixtures(tmp_path: Path) -> Path:
    dst = tmp_path / "src"
    shutil.copytree(FIXTURES, dst)
    return dst


def _rewrite_csv(path: Path, transform) -> None:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    rows = transform(rows)
    with path.open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh, quoting=csv.QUOTE_ALL).writerows(rows)


@pytest.mark.slow
def test_clean_fixtures_build(tmp_path):
    result = _dbt_build(_copy_fixtures(tmp_path), tmp_path / "w.duckdb")
    assert result.returncode == 0, result.stdout[-3000:]


@pytest.mark.slow
def test_missing_month_fails_build(tmp_path):
    src = _copy_fixtures(tmp_path)
    _rewrite_csv(src / "ons_timeseries_JP9O.csv", lambda rows: [r for r in rows if r[0] != "2024 APR-JUN"])
    result = _dbt_build(src, tmp_path / "w.duckdb")
    assert result.returncode != 0
    assert "no_month_gaps" in result.stdout


@pytest.mark.slow
def test_missing_series_file_fails_build(tmp_path):
    src = _copy_fixtures(tmp_path)
    (src / "ons_timeseries_JP9S.csv").unlink()
    result = _dbt_build(src, tmp_path / "w.duckdb")
    assert result.returncode != 0
    assert "assert_registry_series_were_loaded" in result.stdout


@pytest.mark.slow
def test_unit_mixup_fails_build(tmp_path):
    """A sector series published as a count rather than thousands must be caught."""
    src = _copy_fixtures(tmp_path)

    def to_counts(rows):
        out = []
        for r in rows:
            if PERIOD_RE.match(r[0]):
                r = [r[0], str(float(r[1]) * 1000)]
            out.append(r)
        return out

    _rewrite_csv(src / "ons_timeseries_JP9M.csv", to_counts)
    result = _dbt_build(src, tmp_path / "w.duckdb")
    assert result.returncode != 0
    assert "assert_sectors_do_not_exceed_total" in result.stdout


@pytest.mark.slow
def test_wrong_year_on_year_crossing_window_fails_build(tmp_path):
    """If labels were read with the END month's year, Nov-Jan would land a year early."""
    src = _copy_fixtures(tmp_path)
    _rewrite_csv(src / "ons_timeseries_JP9I.csv",
                 lambda rows: [[("2026 NOV-JAN" if r[0] == "2025 NOV-JAN" else r[0]), *r[1:]] for r in rows])
    result = _dbt_build(src, tmp_path / "w.duckdb")
    assert result.returncode != 0


@pytest.mark.slow
def test_suppressed_month_is_kept_as_null(tmp_path):
    src = _copy_fixtures(tmp_path)
    db = tmp_path / "w.duckdb"
    assert _dbt_build(src, db).returncode == 0
    with duckdb.connect(str(db), read_only=True) as con:
        rows = con.execute("""
            select value_status, quality_flag, count(*), count(value)
            from marts.fct_hiring_index_monthly
            where cut_type = 'region' and month = date '2026-03-01'
            group by all
        """).fetchall()
        yoy_after = con.execute("""
            select count(yoy_pct) from marts.fct_hiring_index_monthly
            where cut_type = 'region' and month = date '2027-03-01'
        """).fetchone()[0]
    assert rows == [("suppressed", "suppressed", 6, 0)]
    assert yoy_after == 0


@pytest.mark.slow
def test_renamed_region_fails_build(tmp_path):
    src = _copy_fixtures(tmp_path)
    path = src / "online_job_adverts_by_region.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("North West", "North West England"), encoding="utf-8")
    result = _dbt_build(src, tmp_path / "w.duckdb")
    assert result.returncode != 0
    assert "relationships_stg_ons__online_adverts" in result.stdout


@pytest.mark.slow
def test_unknown_period_label_fails_build(tmp_path):
    src = _copy_fixtures(tmp_path)
    _rewrite_csv(src / "ons_timeseries_JP9I.csv",
                 lambda rows: [[("2026 AUGUST-OCT" if r[0] == "2026 AUG-OCT" else r[0]), *r[1:]] for r in rows])
    # The ingest regex rejects it outright, which is also a loud failure.
    with pytest.raises(ValueError):
        _dbt_build(src, tmp_path / "w.duckdb")
