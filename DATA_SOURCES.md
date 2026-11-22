# Data sources: open UK labour-demand data

This survey was checked against official pages on **22 November 2026**. Later that day, with Freya's approval, the core files were downloaded (see [the last section](#downloaded-files)) and the facts marked *(confirmed from download)* were checked against them. Where a fact could not be confirmed it is marked **unverified**. Re-check anything marked that way before relying on it.

## Summary

| Source | Publisher | Licence | Frequency / lag | History | Region | Sector | Occupation | Seasonally adjusted | Programmatic access |
|---|---|---|---|---|---|---|---|---|---|
| **Vacancy Survey** (AP2Y, VACS02) | ONS | OGL v3.0 | Monthly, rolling 3-month; about 2–3 weeks after the window ends | Apr–Jun 2001 | **No** | 18 SIC 2007 sections | No | Yes (X-13-ARIMA-SEATS) | JSON `/data` endpoint and v1 API, no key |
| Single-month vacancies (X06) | ONS | OGL v3.0 | Monthly | 2001 | No | Yes | No | **No** | xlsx dataset |
| Job openings rate (N4JE) | ONS | OGL v3.0 | Monthly, rolling 3-month | Replaced the vacancy ratio AP2Z on 15 Sep 2026 | No | Yes | No | Yes | JSON `/data`, no key |
| **Textkernel new online job adverts** | ONS (data: Textkernel) | OGL v3.0 | Monthly, about a month behind | Jan 2018 | **12 UK countries and English regions** | No | SOC 2020 | **No** | xlsx dataset |
| Labour demand volumes by SOC 2020 | ONS (data: Textkernel) | OGL v3.0 | Monthly | 2017 | Local authority, ITL2, country | No | 4-digit SOC | No | xlsx dataset |
| **PAYE RTI payrolled employees** | HMRC / ONS | OGL v3.0 | Monthly, flash about 2.5 weeks after month end | Jul 2014 | NUTS1/NUTS3 (moving to ITL) | SIC sections | No | Both SA and NSA tables | xlsx; per-series CDIDs unverified |
| Claimant count | ONS via Nomis | OGL (version not stated on the Nomis page) | Monthly | Long | Region to small area | No | No | Both | Nomis API; key optional |
| **Indeed Hiring Lab job postings** | Indeed | **CC BY 4.0** | Daily (7-day average), updated weekly | 1 Feb 2020 base | GB regions and cities | Indeed's own categories | Partly | Yes | GitHub CSVs, no key |
| Adzuna API | Adzuna | Commercial terms | On demand | Live only | Yes | Own categories | Yes | No | **Key required** |
| Reed jobseeker API | Reed | Terms unverified | On demand | Live only | Yes | Own categories | Partly | No | **Key required** |

## 1. ONS Vacancy Survey: the national and sector anchor

- **What it is:** A survey of about 6,100 businesses. Each is asked how many vacancies it has on a single reference day (the first Friday of the month). ONS publishes 3-month rolling averages. The survey covers Great Britain, and Northern Ireland is weighted in. Agriculture, forestry and fishing are excluded, as are employment agencies. Sources: [QMI](https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/qmis/vacancysurveyqmi) and the [jobs and vacancies bulletin](https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/bulletins/jobsandvacanciesintheuk/latest).
- **Status and licence:** Accredited official statistics, under the Open Government Licence v3.0 ([VACS02 page](https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/unemployment/datasets/vacanciesbyindustryvacs02)).
- **Latest release:** 17 Nov 2026, covering Aug–Oct 2026, with a total of 690k. The next release is due 15 Dec 2026.
- **Revisions:** Each release revises the previous 3 months. Every April, revisions go back about 38 months. **So the pipeline must reload the full series every month, never append.** It already does this.
- **History:** The series starts Apr–Jun 2001.
- **Breakdowns:**
  - VACS02 splits vacancies by industry (18 SIC 2007 sections).
  - VACS03 splits them by business size.
  - X06 gives single-month estimates. These are not seasonally adjusted, are not accredited, and the QMI calls them experimental.
  - **There are no regional or occupation breakdowns.** The QMI says regional estimates are not available.
- **Seasonal adjustment:** The 3-month series are seasonally adjusted with X-13-ARIMA-SEATS.
- **Vacancies per 100 jobs:** The old ratio, AP2Z, was superseded on 15 Sep 2026 by the job openings rate, N4JE. N4JE uses a rolling four-quarter jobs denominator. Its URI is `/employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/n4je/lms`; the `…/peopleinwork/…` path returns 404.
- **Access, confirmed 22 Nov 2026:**
  - `https://www.ons.gov.uk/<series uri>/data` returns JSON. For AP2Y the series URI is `/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/ap2y/lms`.
  - `https://api.beta.ons.gov.uk/v1/data?uri=<series uri>` returns the same JSON.
  - `https://api.beta.ons.gov.uk/v1/search?content_type=timeseries&cdids=AP2Y` finds series.
  - The CSV download (`/generator?format=csv&uri=…`) is still linked on the series page. It was not fetched, because the pipeline uses the JSON, so whether it works is **unverified**.
  - The old v0 API has been [retired](https://developer.ons.gov.uk/retirement/v0api/).
  - Rate limits: 120 requests per 10 seconds and 200 per minute. Exceeding them returns HTTP 429, and ignoring that can earn a block of up to an hour. ONS asks automated clients to send an identifying User-Agent ([bots page](https://developer.ons.gov.uk/bots/)).
  - No API key was needed for any of these calls. No official statement says none is required.
- **Period labels (this matters for the pipeline):**
  - In the JSON, each monthly record has `date: "2026 SEP"` and `label: "2026 AUG-OCT"`.
  - `date` is the **middle** month of the 3-month window.
  - The pipeline keys on `label` and dates each observation by its **last** month, which is how ONS describes it ("August to October 2026").
  - A window that crosses a year boundary carries its **first** month's year *(confirmed from download)*. "2001 NOV-JAN" has `date` "2001 DEC" and sits between "2001 OCT-DEC" and "2001 DEC-FEB", so it ends in January 2002.
  - The JSON `unit` field is empty for AP2Y, even though the values are thousands *(confirmed from download)*.
- **Quality notes:**
  - The response rate was 76.3% in Oct 2026, against an 80% target.
  - The 95% confidence interval is about ±32k on the level, so month-to-month moves of a few thousand are noise.
  - The latest month is an early estimate.
  - ONS notes a methods change in July 2026; its effect on the series is **unverified**.
- **Industry CDIDs** *(confirmed from download, VACS02 Nov 2026)*: `JP9H`–`JP9Y` for SIC sections B–S. Each is in the LMS dataset at `/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/<cdid>/lms`. `JP9Z` is total services (G–S) and is not used. The VACS02 workbook also has a "job openings rate" sheet, `N4JE`–`N4JX`.
- **Rounding** *(confirmed from download)*: values are whole thousands. Mining (B), energy (D) and water (E) average 1–4k, and mining reads 0 for Jun–Sep 2020.

## 2. ONS / Textkernel new online job adverts: the regional cut

- **Supplier change:** ONS switched from Adzuna to Textkernel in its [23 Jan 2025 real-time indicators bulletin](https://www.ons.gov.uk/economy/economicoutputandproductivity/output/bulletins/economicactivityandsocialchangeintheukrealtimeindicators/23january2025). Textkernel scrapes about 90k job boards. The Adzuna series ran Feb 2018–Oct 2024, is discontinued, and is **not comparable** with the Textkernel series. Don't splice the two.
- **Still published:** Yes. The [Textkernel new online job adverts dataset](https://www.ons.gov.uk/economy/economicoutputandproductivity/output/datasets/textkernelnewonlinejobadverts) was last released 22 Oct 2026, with the next release "to be announced". It is official statistics in development, under OGL v3.0. It is listed in the [19 Nov 2026 real-time indicators release](https://www.ons.gov.uk/economy/economicoutputandproductivity/output/bulletins/economicactivityandsocialchangeintheukrealtimeindicators/latest).
- **Measure:**
  - A count of *new* adverts: adverts that first appeared in the calendar month, rounded to the nearest 5.
  - It is **not an index** and **not seasonally adjusted**.
  - History starts around Jan 2018.
- **Breakdowns:** 12 UK countries and English regions, which line up with ITL1. Occupation is coded to SOC 2020. There is no industry breakdown.
- **Format** *(confirmed from download, release of 22 Oct 2026)*:
  - The xlsx has sheets "Cover", "Contents", "Notes", "1.Region NSA", "2.Occupation 2-Digit NSA" and "3.Occupation 4-Digit NSA".
  - In "1.Region NSA", the header row reads `Month, Total UK, <9 English regions>, England, Scotland, Wales, Northern Ireland, Unknown`.
  - Months run from Jan 2018 to Sep 2026, as dates.
  - Unavailable values are marked `[x]`.
  - The file name changes each release, so `pipeline/fetch.py` reads the link from the dataset page.
- **Notes in the workbook** *(confirmed from download)*:
  - Oct 2025–Feb 2026 and Jun–Sep 2026 are **partially imputed**, because ONS couldn't get accurate data from a major source.
  - **Mar 2026 is suppressed.**
  - English regions don't sum to England, because some adverts are assigned only to country level.
  - Textkernel's methodology and taxonomy revisions back to 2017 can cause step changes. For example, London's level is far below its 2019 average while most regions are above theirs.
- **More detailed sister release:** "Labour demand volumes by SOC 2020" adds local authority and ITL2 geography, 4-digit SOC, and both stock and flow measures from 2017 ([user guide](https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/methodologies/measuringlabourdemandvolumesacrosstheukusingtextkerneldatauserguide)).
- **Caveats from the user guide:**
  - Adverts are not vacancies. The Aug 2024 advert stock was 1.43m, against 860k in the Vacancy Survey.
  - Deduplication is imperfect.
  - SOC coding is about 65% accurate at 4-digit level and 74% at 2-digit.
  - Location can be wrong (for example, a head-office address), and 4.7% of adverts have no known location.
  - Changes to source sites cause breaks (for example July 2023 and May 2024).
  - Recent months are revised.

## 3. HMRC PAYE Real Time Information: employment momentum and a denominator

- **Status and licence:** Accredited official statistics since July 2025, under OGL v3.0 ([bulletin](https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/earningsandworkinghours/bulletins/earningsandemploymentfrompayasyouearnrealtimeinformationuk/latest)).
- **Frequency and lag:** Monthly. A flash estimate comes about 2.5 weeks after the month ends and is revised the following month.
- **History:** From July 2014.
- **Breakdowns:** Region (NUTS1 and NUTS3; ONS plans to move to ITL by the end of 2026), SIC section, age and local authority. There are both seasonally adjusted and unadjusted tables, plus a revisions triangle.
- **Access:** xlsx only. No dedicated API was found, and per-series CDIDs are **unverified**.
- **Why it matters:** It is the only accredited monthly region × industry series. It could put regional advert counts in proportion (adverts per 1,000 payrolled employees). It is **not in milestone 1**.

## 4. Nomis

- **Access:** API pattern `https://www.nomisweb.co.uk/api/v01/dataset/NM_x_1.data.csv?geography=…&time=latest` ([API help](https://www.nomisweb.co.uk/api/v01/help)). Guests can request up to 25,000 cells per call. A **free, optional** user ID removes that cap. A key is not required for this project's volumes.
- **Licence:** Crown copyright under the OGL, with attribution "Source: Office for National Statistics" ([copyright page](https://www.nomisweb.co.uk/home/copyright.asp)).
- **Claimant count:** Monthly and available down to local level. It measures labour *supply* slack, not demand. Its status is "official statistics in development" or "experimental", depending on the page.
- **Vacancies:** Nomis has no current vacancy data. Jobcentre Plus vacancies stopped in 2012.

## 5. Job-ad APIs

| API | Key | Terms relevant to a published index | Verdict |
|---|---|---|---|
| [Adzuna](https://developer.adzuna.com/docs/terms_of_service) | Free key, registration required | Using the data commercially needs a written agreement, and resale is prohibited. Trial data must not be used for aggregation (including vacancy counts and average salaries) without consent. Personal or academic research is allowed with attribution. | **Avoid** unless Adzuna agrees in writing |
| [Reed jobseeker API](https://www.reed.co.uk/developers/jobseeker) | Key required (HTTP Basic auth) | No API terms page found, and rate limits are unverified. It covers one job board only, so it is a biased sample. | **Avoid** for the index |
| DWP Find a Job | Unknown | Listed in the government API catalogue, but the page returned 404. Terms are unverified. | Revisit later |
| [Indeed Hiring Lab](https://github.com/hiring-lab/job_postings_tracker) | **None**: CSVs on GitHub | **CC BY 4.0.** It includes GB aggregate, sector, regional and city files. Values are % change since 1 Feb 2020, seasonally adjusted. Last commit 17 Nov 2026. Sectors use Indeed's own taxonomy, not SIC. | **Good optional cross-check** |

## 6. Other ONS series considered

- **Business Insights and Conditions Survey (BICS):** Fortnightly questions on recruitment difficulty, by industry and size. The response rate was about 25%, and it is official statistics in development. Useful colour, but too noisy for an index.
- **Labour Force Survey:** ONS will not seek reaccreditation. It is volatile for 2023–24 and for small breakdowns. Avoid it for monthly regional cuts.
- **Workforce jobs (JOBS05):** Quarterly region × industry. A possible denominator, but it is quarterly.

## Recommended core set

The goal is a monthly index with sector and regional cuts that a reader can trust and reproduce.

1. **ONS Vacancy Survey: AP2Y (headline) and VACS02 (by industry).**
   - Accredited and seasonally adjusted.
   - 25 years of history, an open licence and keyless JSON access.
   - It is the headline and the sector cut.
   - Its limit is that it has no regions.
2. **ONS Textkernel new online job adverts by region.**
   - The only open, OGL-licensed regional measure of hiring demand.
   - Not seasonally adjusted and "in development", so the report leads on year-on-year change for regions and says why.
3. **Later, PAYE RTI payrolled employees by region and industry.** Useful as context and a denominator.
4. **Optional, Indeed Hiring Lab GB.** A timely, CC BY 4.0, seasonally adjusted cross-check, if Freya is happy to include a commercial source.

Milestone 1 implements sources 1 and 2.

**Not recommended:** Adzuna and Reed (key, terms and redistribution problems), and anything that would splice the Adzuna and Textkernel advert series.

## Downloaded files

These were downloaded on 22 Nov 2026 with Freya's approval. They are git-ignored in `data/raw/`, and `python -m pipeline.fetch` re-downloads them.

| File | Source | Size |
|---|---|---|
| `ons_timeseries_AP2Y.json` and 18 × `ons_timeseries_JP9?.json` | ONS `<series uri>/data`, LMS dataset, release of 17 Nov 2026 | about 95 KB each |
| `online_job_adverts_textkernel.xlsx` | `newonlinejobadvertsdatasetbytextkernel221026.xlsx`, release of 22 Oct 2026 | 365 KB |
| VACS02 `vacs02nov2026.xlsx` | Read once to get the industry CDIDs, then deleted | 197 KB |
