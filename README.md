# UK Hiring Index

A monthly index of UK hiring demand built only from open ONS data, with a tested pipeline anyone can rerun and a short written report.

**Stack:** Python · DuckDB · dbt (dbt-duckdb) · pytest · pandas · matplotlib · Jupyter/nbconvert

**Latest result (Aug–Oct 2026, ONS release of 17 Nov 2026):** the index stands at **83.4** (2019 average = 100). UK vacancies averaged 690,000, down 3.0% on the previous three months and 5.0% on a year earlier. Only 3 of the 15 ranked sectors had more vacancies than a year before.

![UK Hiring Index, 2019 = 100](docs/headline.png)

## The question

Commercial recruitment-market reports come out monthly, but their data and method are usually closed. Can the same job be done in the open?

- **Open inputs.** Only open-licensed public data (ONS, under the Open Government Licence).
- **Open method.** Every number in the report comes from a dbt model with tests, and the method is written down here.
- **Honest limits.** Each report says what the data can't tell you.

## What it found

**Hiring demand is about a sixth below its 2019 level and still falling.** Vacancies peaked at 156.4 on the index in Apr–Jun 2022. Since then, 49 of the 53 rolling three-month periods have been lower than the three months before.

**Most sectors are down on the year.** Real estate (+10.0%), manufacturing (+4.3%) and transport and storage (+3.3%) were the only ranked sectors up. Other service activities (−21.4%), arts and recreation (−13.3%) and accommodation and food (−10.4%) fell most.

![Vacancies by sector, change on a year earlier](docs/sectors.png)

**Online adverts have not pulled away from the vacancies employers report.** A common worry is that many advertised jobs are never meant to be filled. No public data shows intent, but if a growing share of adverts were for roles nobody is filling, new online adverts would rise relative to the vacancies businesses say they are actively recruiting for. They haven't: the ratio averaged 0.96 over the last 12 comparable months, against 1.10 in 2018–2019.

![New online adverts per surveyed vacancy](docs/adverts_vs_vacancies.png)

This does not rule "ghost jobs" out. The two series measure different things (new adverts posted in a month against vacancies open on a day), duplicates are only partly removed, and ONS partly estimated the advert figures for much of 2025–26 (the grey line). The report spells these limits out.

**Regional figures are published with warnings.** They come from online adverts, the only open regional measure. In the current data nine of the last twelve months are partly imputed by ONS and March 2026 is suppressed, so the report flags them rather than hiding them.

## Engineering highlights

- **Layered dbt project.** Raw → staging → intermediate → marts, with series and region registries as seeds, so adding a series is a one-line change to a CSV and not a code change.
- **44 data tests, including custom generic tests.** No gaps in any monthly series, complete base periods, every index averaging exactly 100 over its base, sectors never summing above the total, and every registered series actually arriving in the load.
- **Tests that break the data on purpose.** The pytest suite corrupts copies of the inputs (a dropped month, a unit mix-up, a renamed region, a year-end window dated the wrong way) and checks that each one makes the build fail. A test suite that only ever passes proves little.
- **Real-data traps found and pinned down.** ONS labels a three-month window that crosses a year end with its *first* month's year, so "2025 NOV-JAN" ends in January 2026. Reading it the other way dates those windows a year early; a dbt test now guards against it.
- **Statistical care.** Changes on rolling three-month averages are measured against the previous *non-overlapping* period, as ONS does. Unadjusted advert counts are only compared year on year. Sectors too small to survive rounding are shown but not ranked.
- **Data-quality flags carried through to the reader.** Months ONS imputed or suppressed stay as flagged gaps all the way to the report, so a comparison never silently uses the wrong months.
- **One command, fully reproducible.** `python run.py` ingests, builds, tests and renders the report, and the report is only rendered if every test passed. No API keys are needed.

## How to run

Needs Python 3.11 or later. Windows commands shown; on macOS or Linux use `.venv/bin/`.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py                 # synthetic fixtures → dbt build → report/output/monthly_report.html
.venv\Scripts\python -m pytest              # unit tests plus the break-the-data tests (about 1–2 minutes)
```

To run on real data, first download the latest files into `data/raw/`: 19 ONS series as JSON plus the Textkernel workbook, about 2.8 MB, no key needed. Then run the pipeline on them:

```powershell
.venv\Scripts\python -m pipeline.fetch
.venv\Scripts\python run.py --source raw
```

After each new Textkernel release, check the workbook's **Notes** sheet for imputed or suppressed months and update `dbt/seeds/source_quality_flags.csv`. Those notes are prose, so this step is not automated.

Other useful commands:

- `python scripts/make_fixtures.py` regenerates the synthetic fixtures.
- `python scripts/build_report_notebook.py` regenerates the report notebook from its template.
- `run.py --skip-report` stops after the dbt build.

## Method

| | Choice | Why |
|---|---|---|
| **Headline** | ONS Vacancy Survey, total UK vacancies (series AP2Y) | Accredited official statistics. Seasonally adjusted by ONS. History from 2001. |
| **Sector cut** | ONS vacancies by industry (VACS02), SIC 2007 sections | Same survey as the headline, so the two are consistent. Also seasonally adjusted by ONS. |
| **Regional cut** | ONS / Textkernel **new online job adverts** by ITL1 region | The Vacancy Survey has no regional breakdown, and this is the only open regional measure of hiring demand. |
| **Index base** | Each series' **2019 monthly average = 100** | 2019 is the last full year before the pandemic. A whole year as the base avoids an odd single month setting the scale. The base is set in `dbt/dbt_project.yml` (`base_start`, `base_end`). |
| **Seasonal adjustment** | **None of our own** | Vacancy series are already adjusted by ONS. Advert counts are not adjusted, so for regions the report leads on **year-on-year** change. Adjusting them ourselves (e.g. X-13 or STL) is a possible later step. |
| **Short-term change** | For Vacancy Survey series, change on the **previous non-overlapping 3 months** | The series are rolling 3-month averages, so consecutive months share two-thirds of their data. ONS makes the same comparison. Month-on-month is still shown, with that caveat. |
| **Dating** | A rolling window is dated by its **last** month ("Aug–Oct 2026" → 2026-10) | This matches how ONS describes it. ONS's JSON `date` field is the middle month, so we use its `label` field instead. |
| **Dating across a year end** | ONS labels a window with its **first** month's year ("2025 NOV-JAN" ends in Jan 2026) | Checked against the real AP2Y file. A dbt test fails if this is ever read the other way. |
| **Revisions** | Every run reloads every series in full | ONS revises the last 3 months every release and about 3 years back every April. |
| **Gaps and imputation** | Months ONS suppressed (March 2026 adverts) stay as empty rows, and months ONS partly imputed are flagged in the report | Changes against a missing month come out blank instead of comparing the wrong months. The flags come from the ONS workbook's own notes, in `dbt/seeds/source_quality_flags.csv`. |
| **Small sectors** | Sectors averaging under 10k vacancies in 2019 (mining, energy, water) are shown but not ranked | ONS rounds to the nearest thousand, so a 1k-to-2k move reads as +100%. Mining genuinely rounds to 0 in mid-2020. |

Percentage changes are calculated on the underlying levels, so they are the same whether you read them off the index or the raw figures.

### Pipeline

```
data/fixtures or data/raw
        │  pipeline/ingest.py   (reads ONS /data JSON or CSV downloads, and the wide regional adverts table)
        ▼
DuckDB  raw.*                    (as published, values still text)
        │  dbt (dbt-duckdb)
        ▼
staging.*        parse period labels, dates and units
intermediate.*   join to registries (seeds) of series and ITL1 regions
marts.fct_hiring_index_monthly   index, month-on-month, 3-month and year-on-year change per series
marts.rpt_latest_by_cut          latest month per series, ranked within sector and region
marts.rpt_release_summary        headline figures and where the data came from
marts.rpt_adverts_vs_vacancies   UK online adverts against surveyed vacancies, month by month
        │  report/monthly_report.ipynb → nbconvert
        ▼
report/output/monthly_report.html
```

**Tests.** `dbt build` runs 44 data tests. They check that:

- no month is missing from any series
- every series covers the whole base period
- each index averages exactly 100 over the base period
- sectors never add up to more than the total (this catches thousands-versus-count mix-ups and wrong series codes)
- every series in the registry actually arrived in the load
- every region name is a known ITL1 region
- period labels parse and keys are unique
- the adverts-to-vacancies ratio is only calculated when all three months of adverts were published

`pytest` (22 tests) checks the ingest code, including the xlsx reader. It also **breaks copies of the fixtures on purpose** and checks that each one makes the build fail:

- a dropped month
- a missing file
- a unit mix-up
- a renamed region
- a malformed label
- a year-end window dated the wrong way

It also checks that a suppressed month survives as an empty row.

## Repository layout

| Path | What it is |
|---|---|
| `DATA_SOURCES.md` | Survey of open UK labour-demand data, and the recommended core set |
| `pipeline/fetch.py` | Downloads the latest ONS files into `data/raw/` |
| `pipeline/ingest.py` | Loads source files into DuckDB |
| `dbt/` | Models, seeds (series and region registries) and tests |
| `report/` | Report notebook; rendered HTML goes to `report/output/` (git-ignored) |
| `scripts/` | Fixture and notebook generators |
| `data/fixtures/` | **Synthetic** test data in the shape of the real files (real series codes and layout, invented numbers). Not ONS data. |
| `data/raw/` | Real downloads (git-ignored; `pipeline/fetch.py` fetches them) |
| `docs/` | Charts from the latest real-data run, used in this README |

## Design choices still open

The method above is a first version. These are the choices most likely to change:

- **Regional cut.** Keep publishing regions with ONS's quality warnings, or hold them back until the Textkernel data settles.
- **Base period.** 2019 = 100 now. Feb 2020 = 100 would match ONS and Indeed charts.
- **Seasonal adjustment of adverts.** Not done; the report uses year-on-year change. The history is short (2018 onwards) and has source breaks.
- **More series.** PAYE payrolled employees as a denominator, the ONS job openings rate, or Indeed Hiring Lab postings (CC BY 4.0).
- **A sharper ghost-jobs test.** ONS's labour demand volumes release has adverts *open* as well as *new*. Postings staying up longer would be a better sign of stale roles.
- **Keyed APIs are deliberately not used.** Adzuna and Reed need a key, and Adzuna's terms restrict publishing aggregates. See `DATA_SOURCES.md`.
- **Raw snapshots are not committed.** `pipeline/fetch.py` downloads them, which keeps the repo small but means an old report can't be rebuilt exactly after ONS revises.

## Licence

Code: [MIT](LICENSE).

Data: the ONS figures shown in the charts and reports contain public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source: Office for National Statistics. The files in `data/fixtures/` are synthetic and are not ONS data.
