"""Run the whole pipeline: ingest -> dbt build (models + tests) -> render report.

    python run.py                    # fixtures (default)
    python run.py --source raw       # real files placed in data/raw
    python run.py --skip-report      # stop after dbt build

The dbt build fails on any test failure, and the report is only rendered if
the build passed.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from pipeline.ingest import DEFAULT_DB, ingest

ROOT = Path(__file__).resolve().parent
DBT_DIR = ROOT / "dbt"
REPORT_NB = ROOT / "report" / "monthly_report.ipynb"
REPORT_OUT = ROOT / "report" / "output"


def bin_path(name: str) -> str:
    """Prefer tools from the same environment as this interpreter."""
    scripts = Path(sys.executable).parent
    for candidate in (scripts / f"{name}.exe", scripts / name):
        if candidate.exists():
            return str(candidate)
    return name


def run(cmd: list[str], env: dict[str, str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=env)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["fixtures", "raw"], default="fixtures")
    parser.add_argument("--skip-report", action="store_true")
    args = parser.parse_args()

    env = {**os.environ, "HIRING_INDEX_DB": str(DEFAULT_DB), "PYTHONIOENCODING": "utf-8"}

    print(f"Ingest ({args.source}):", ingest(args.source, DEFAULT_DB))

    run([bin_path("dbt"), "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)], env)

    if args.skip_report:
        return
    REPORT_OUT.mkdir(parents=True, exist_ok=True)
    run(
        [
            bin_path("jupyter"), "nbconvert", "--to", "html", "--execute", "--no-input",
            "--output-dir", str(REPORT_OUT), "--output", "monthly_report.html", str(REPORT_NB),
        ],
        env,
    )
    print(f"Report: {REPORT_OUT / 'monthly_report.html'}")


if __name__ == "__main__":
    main()
