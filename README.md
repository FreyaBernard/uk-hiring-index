# UK Hiring Index *(working title)*

A monthly index of UK hiring demand built only from open data, with a pipeline anyone can rerun and a short written report each month.

> **Status: milestone 1.** The pipeline, tests and report template work end to end on **real ONS data** (releases of 22 Oct and 17 Nov 2026, downloaded 22 Nov 2026 with Freya's approval). They also work on synthetic fixtures for tests. Nothing has been published yet; see [Decisions for Freya](#decisions-for-freya).

## The idea

Commercial recruitment-market reports come out monthly, but their data and method are usually closed. This project does the same job in the open:

- **Open inputs.** Only open-licensed public data (ONS, under the Open Government Licence).
- **Open method.** Every number in the report comes from a dbt model with tests, and the method is written down here.
- **Honest limits.** Each report says what the data can't tell you.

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
        │  report/monthly_report.ipynb → nbconvert
        ▼
report/output/monthly_report.html
```

**Tests.** `dbt build` runs 36 data tests. They check that:

- no month is missing from any series
- every series covers the whole base period
- each index averages exactly 100 over the base period
- sectors never add up to more than the total (this catches thousands-versus-count mix-ups and wrong series codes)
- every series in the registry actually arrived in the load
- every region name is a known ITL1 region
- period labels parse and keys are unique

`pytest` (22 tests) checks the ingest code, including the xlsx reader. It also **breaks copies of the fixtures on purpose** and checks that each one makes the build fail:

- a dropped month
- a missing file
- a unit mix-up
- a renamed region
- a malformed label
- a year-end window dated the wrong way

It also checks that a suppressed month survives as an empty row.

## How to run

Needs Python 3.11 or later. Windows commands shown; on macOS or Linux use `.venv/bin/`.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py                 # ingest fixtures → dbt build → report/output/monthly_report.html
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
| `data/raw/` | Real downloads (git-ignored until we decide to publish snapshots) |

## Decisions for Freya

These are your calls. Nothing below has been done yet.

1. **Name.** "UK Hiring Index" is a placeholder. Other options: "Open Vacancy Index" or "UK Hiring Demand Tracker". Check the name isn't already taken by a commercial index.
2. **Whether to publish the regional cut yet.** In the current Textkernel data:
   - nine of the last twelve months are partly imputed by ONS
   - March 2026 is suppressed
   - location reclassification causes step changes (London's level is far below 2019 while other regions are above)

   Options: publish regions with the warnings (current template), hold them back until the data settles, or show them only as year-on-year changes.
3. **Series.** Is the recommended core set right (Vacancy Survey for headline and sectors, Textkernel adverts for regions)? Optional additions:
   - **PAYE RTI payrolled employees**, as context and a denominator (adverts per 1,000 employees)
   - **N4JE**, the ONS job openings rate
   - **Indeed Hiring Lab GB postings**: CC BY 4.0 and no key, but a commercial company's data with its own sector categories
4. **Base period.** 2019 = 100 (current choice), or something else, such as Feb 2020 = 100 to match ONS and Indeed charts.
5. **Seasonally adjust the regional advert counts ourselves?** Currently no; the report uses year-on-year change. Adjusting them is more work, and the history is short (2018 onwards, with source breaks).
6. **Publishing cadence.** The Vacancy Survey comes out mid-month, usually a Tuesday (next: 15 Dec 2026), and Textkernel adverts come out monthly. Options:
   - publish a day or two after each Vacancy Survey release
   - wait until both sources are in
7. **Where to publish.**
   - GitHub Pages for the HTML report (simplest; the pipeline could run on a scheduled GitHub Action)
   - an Evidence.dev site, if you want an interactive site rather than a page
   - a newsletter platform later, which could link to the page
8. **Keyed APIs.** The recommendation is **not** to use Adzuna or Reed. Both need a key, and Adzuna's terms restrict publishing aggregates without a written agreement. If you want one anyway, you would register and keep the key yourself; this repo will never store keys. The Nomis key is optional and not needed at this volume.
9. **Commit raw snapshots?** Committing each month's downloaded files would make every report reproducible from the repo alone. This is allowed under the OGL, but it grows the repo. The alternative is to fetch them on each run.

## How AI was used

Milestone 1 was drafted with Claude (an AI assistant), working in this repository at Freya's direction:

- **Research.** Claude researched the sources by reading official ONS, Nomis and API documentation pages, and wrote `DATA_SOURCES.md`. It marked the facts it could not confirm as unverified.
- **Code.** Claude wrote the first version of the pipeline, dbt models, tests, fixtures and report template, and ran them locally.
- **Fixtures.** The synthetic fixtures were generated by a script. They are deliberately fake so that no real figures are invented.
- **Real data.** Once Freya approved the downloads, Claude fetched the ONS files and adapted the pipeline to the real formats. The commit history records what the real data changed.
- **What's left for Freya.** The method choices above are first proposals. The decisions list is the part Freya decides. Reviewing the code and checking against the live data are hers too.

The commit history shows how the work was actually done, with real timestamps.

## Licence

Code: to be decided (MIT suggested). Data used in reports: Contains public sector information licensed under the Open Government Licence v3.0. Source: Office for National Statistics.
