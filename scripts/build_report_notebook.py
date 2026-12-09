"""Generate report/monthly_report.ipynb, the monthly report template.

The notebook is generated from this script, so changes to the template show
up as a readable diff here. Edit this file, then run:

    python scripts/build_report_notebook.py

run.py executes the notebook and renders it to HTML with the code hidden.
"""

from pathlib import Path

import nbformat as nbf

OUT = Path(__file__).resolve().parents[1] / "report" / "monthly_report.ipynb"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))   # noqa: E731
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))     # noqa: E731

code(r'''
import os
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import HTML, Markdown, display

DB = os.environ.get("HIRING_INDEX_DB", str(Path.cwd().parent / "warehouse" / "hiring_index.duckdb"))
con = duckdb.connect(DB, read_only=True)
q = lambda sql: con.execute(sql).df()

summary = q("select * from marts.rpt_release_summary").iloc[0]
latest = q("select * from marts.rpt_latest_by_cut")
history = q("select * from marts.fct_hiring_index_monthly order by month")

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
def window(ts):
    """Name a rolling three-month period by its last month, as ONS does: 'Aug to Oct 2026'."""
    ts = pd.Timestamp(ts)
    start = MONTHS[(ts.month - 3) % 12]
    return f"{start} to {MONTHS[ts.month - 1]} {ts.year}"
def month(ts):
    ts = pd.Timestamp(ts)
    return f"{MONTHS[ts.month - 1]} {ts.year}"
def pct(x):
    return "n/a" if pd.isna(x) else f"{x:+.1f}%"
def moved(x):
    """Prose for a change without double negatives: 'up 2.1%', 'down 4.0%', 'broadly flat (-0.1%)'."""
    if pd.isna(x):
        return "not comparable"
    if abs(x) < 0.5:
        return f"broadly flat ({x:+.1f}%)"
    return f"{'up' if x > 0 else 'down'} {abs(x):.1f}%"

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "font.size": 10})
INK, MUTED, ACCENT = "#1f2937", "#9ca3af", "#2563eb"
def pad_x(ax, values, frac=0.22):
    """Leave room either side of zero so value labels don't collide with axis labels."""
    lo, hi = min(0, values.min()), max(0, values.max())
    span = (hi - lo) or 1
    ax.set_xlim(lo - frac * span * (lo < 0), hi + frac * span * (hi > 0) + 0.02 * span)
''')

code(r'''
if summary.is_fixture_data:
    display(HTML(
        '<div style="border:3px solid #b91c1c;background:#fef2f2;color:#7f1d1d;padding:12px 16px;'
        'font-weight:600;border-radius:6px">'
        'SYNTHETIC FIXTURE DATA. Every number below is invented and exists only to test the pipeline. '
        'This is not a statement about the UK labour market.</div>'))
if summary.unconfirmed_series:
    display(Markdown(f"> **Note:** {int(summary.unconfirmed_series)} sector series still use placeholder codes "
                     "that have not been checked against the live ONS dataset."))
''')

code(r'''
ref = window(summary.reference_month)
display(Markdown(f"""
# UK Hiring Index: {ref}

**The index stands at {summary.headline_index:.1f}** (2019 average = 100).
Vacancies averaged **{summary.headline_vacancies_thousands:,.0f}k** in {ref}.
That is **{moved(summary.change_on_3m_pct)}** on the previous three months
and **{moved(summary.yoy_pct)}** on a year earlier.

| | Value |
|---|---|
| Headline index (2019 = 100) | **{summary.headline_index:.1f}** |
| Change on previous 3 months | {pct(summary.change_on_3m_pct)} |
| Change on a year earlier | {pct(summary.yoy_pct)} |
| Month-on-month (overlapping windows, see note) | {pct(summary.mom_pct)} |

<small>Source: ONS Vacancy Survey (series AP2Y), seasonally adjusted, rolling three-month average.
Latest source release: {summary.latest_source_release_date:%d %b %Y}.</small>
"""))
''')

code(r'''
total = history[history.cut_type == "total"]
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.axhline(100, color=MUTED, lw=1, ls="--")
ax.plot(total.month, total.index_value, color=ACCENT, lw=2)
ax.scatter(total.month.iloc[-1:], total.index_value.iloc[-1:], color=ACCENT, zorder=3)
ax.annotate(f"{total.index_value.iloc[-1]:.1f}", (total.month.iloc[-1], total.index_value.iloc[-1]),
            xytext=(6, 0), textcoords="offset points", va="center", color=INK, fontweight="bold")
ax.set_title("UK Hiring Index, 2019 average = 100", loc="left", color=INK)
ax.set_ylabel("Index")
plt.tight_layout(); plt.show()
''')

md(r'''
## Sectors: who moved most

Vacancies by industry (SIC 2007 sections) from the ONS Vacancy Survey. Each industry is indexed to its own 2019 average,
so the index shows how hiring demand in that sector compares with before the pandemic, not how big the sector is.
''')

code(r'''
all_sec = latest[latest.cut_type == "sector"]
sec = all_sec[all_sec.is_rankable].sort_values("yoy_pct")
small = all_sec[~all_sec.is_rankable]
top, bottom = sec.iloc[-1], sec.iloc[0]
display(Markdown(
    f"Over the year to {window(sec.month.max())}, vacancies did best in **{top.cut_label}** ({moved(top.yoy_pct)}) "
    f"and worst in **{bottom.cut_label}** ({moved(bottom.yoy_pct)}). "
    f"Of {len(sec)} sectors ranked, {(sec.yoy_pct > 0).sum()} had more vacancies than a year earlier."
    + (f" Not ranked, because they have only a few thousand vacancies and ONS rounds to the nearest thousand: "
       f"{', '.join(small.cut_label)}." if len(small) else "")))

fig, ax = plt.subplots(figsize=(8, 0.45 * len(sec) + 0.8))
colors = [ACCENT if v >= 0 else "#dc2626" for v in sec.yoy_pct]
ax.barh(sec.cut_label, sec.yoy_pct, color=colors)
ax.axvline(0, color=INK, lw=0.8)
pad_x(ax, sec.yoy_pct)
for y, v in enumerate(sec.yoy_pct):
    ax.annotate(pct(v), (v, y), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                ha="left" if v >= 0 else "right", va="center", fontsize=9)
ax.set_title("Vacancies, change on a year earlier", loc="left", color=INK)
ax.grid(axis="y", visible=False)
plt.tight_layout(); plt.show()

display(sec.sort_values("yoy_pct", ascending=False)[
    ["cut_code", "cut_label", "value", "index_value", "change_on_3m_pct", "yoy_pct"]
].rename(columns={"cut_code": "SIC", "cut_label": "Sector", "value": "Vacancies (k)", "index_value": "Index (2019=100)",
                  "change_on_3m_pct": "On 3 months %", "yoy_pct": "On year %"}).style.format(precision=1).hide(axis="index"))
''')

md(r'''
## Regions: new online job adverts

The Vacancy Survey has no regional breakdown, so regions use ONS's Textkernel series: counts of **new online job adverts**
in each month. They are **not seasonally adjusted**, so the fair comparison is with the same month a year earlier.
Month-on-month moves mostly reflect the calendar.
''')

code(r'''
reg = latest[latest.cut_type == "region"].sort_values("yoy_pct")
spans = q("""select flag, note, month_start, month_end from reference.source_quality_flags
             where source = 'ons_textkernel_online_adverts' order by month_start""")
if not spans.empty:
    items = "".join(
        f"<li><b>{r.flag.capitalize()}</b>, {month(r.month_start)}"
        + (f" to {month(r.month_end)}" if r.month_start != r.month_end else "") + f": {r.note}</li>"
        for _, r in spans.iterrows())
    latest_flag = reg.quality_flag.dropna().unique()
    display(HTML(
        '<div style="border-left:4px solid #d97706;background:#fffbeb;padding:8px 14px;margin:8px 0">'
        '<b>Data quality warnings from ONS for this series</b>'
        + (f' (<b>the latest month shown is {latest_flag[0]}</b>)' if len(latest_flag) else '')
        + f'<ul style="margin:6px 0">{items}</ul>'
        'Textkernel has also revised its location classification back to 2017, which ONS says can cause '
        'step changes. Year-on-year comparisons are more reliable than comparisons with 2019, but a comparison '
        'between an imputed month and a normal one is still shaky.</div>'))
if reg.empty:
    display(Markdown("_No regional data in this build._"))
else:
    top, bottom = reg.iloc[-1], reg.iloc[0]
    display(Markdown(
        f"Compared with {month(reg.month.max() - pd.DateOffset(years=1))}, new adverts in {month(reg.month.max())} did best in "
        f"**{top.cut_label}** ({moved(top.yoy_pct)}) and worst in **{bottom.cut_label}** ({moved(bottom.yoy_pct)}). "
        f"{(reg.yoy_pct > 0).sum()} of {len(reg)} regions tracked were up on a year earlier."))
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(reg) + 0.8))
    ax.barh(reg.cut_label, reg.yoy_pct, color=[ACCENT if v >= 0 else "#dc2626" for v in reg.yoy_pct])
    ax.axvline(0, color=INK, lw=0.8)
    pad_x(ax, reg.yoy_pct)
    for y, v in enumerate(reg.yoy_pct):
        ax.annotate(pct(v), (v, y), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                    ha="left" if v >= 0 else "right", va="center", fontsize=9)
    ax.set_title(f"New online job adverts, {month(reg.month.max())} vs a year earlier", loc="left", color=INK)
    ax.grid(axis="y", visible=False)
    plt.tight_layout(); plt.show()

    hist = history[history.cut_type == "region"].copy()
    # min_periods=11 bridges a single suppressed month instead of blanking the next year.
    hist["rolling_12m"] = hist.groupby("series_id")["value"].transform(lambda s: s.rolling(12, min_periods=11).mean())
    base = hist[hist.month.dt.year == 2019].groupby("series_id")["value"].mean()
    hist["rolling_index"] = 100 * hist.rolling_12m / hist.series_id.map(base)
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.axhline(100, color=MUTED, lw=1, ls="--")
    for sid, g in hist.groupby("series_id"):
        ax.plot(g.month, g.rolling_index, lw=1.5, label=g.cut_label.iloc[0])
    ax.set_title("New adverts, 12-month rolling average, 2019 = 100", loc="left", color=INK)
    ax.legend(fontsize=7, ncol=4, frameon=False)
    plt.tight_layout(); plt.show()
''')

md(r'''
## Are job adverts drifting away from real vacancies?

A common worry is that many advertised jobs are never meant to be filled. No public data shows an employer's intent,
but the two sources here give an indirect check. The Vacancy Survey asks about 6,100 businesses how many vacancies
they are **actively recruiting for**. Online adverts count what is **posted**. If a growing share of adverts were for
roles nobody is filling, adverts would rise relative to surveyed vacancies over time.
''')

code(r'''
avv = q("select * from marts.rpt_adverts_vs_vacancies order by month")
if avv.adverts_per_vacancy.notna().sum() == 0:
    display(Markdown("_Not enough overlapping data in this build to compare the two sources._"))
else:
    yearly = (avv.assign(year=avv.month.dt.year)
                 .groupby("year")
                 .agg(adverts=("new_adverts_3m_avg", "mean"), vacancies=("vacancies", "mean"),
                      ratio=("adverts_per_vacancy", "mean"), months=("adverts_per_vacancy", "count"),
                      flagged=("window_has_quality_flag", "any"))
                 .reset_index())
    pre = yearly[yearly.year <= 2019].ratio.mean()
    recent = avv.dropna(subset=["adverts_per_vacancy"]).tail(12)
    display(Markdown(
        f"Over the last 12 comparable months the ratio averaged **{recent.adverts_per_vacancy.mean():.2f}** new adverts "
        f"per open vacancy, against **{pre:.2f}** before the pandemic (2018–2019). "
        + ("That is **not** an upward drift: on this measure, adverts have not pulled away from the vacancies employers report."
           if recent.adverts_per_vacancy.mean() <= pre else
           "That is higher than before the pandemic, which is consistent with, but does not prove, more adverts for roles that are not being filled.")))

    fig, ax = plt.subplots(figsize=(8, 3.2))
    ok = avv[~avv.window_has_quality_flag]
    ax.plot(avv.month, avv.adverts_per_vacancy, color=MUTED, lw=1.2, label="Window includes months ONS imputed or suppressed")
    ax.plot(ok.month, ok.adverts_per_vacancy.where(ok.month.diff().dt.days.fillna(31) < 40), color=ACCENT, lw=2,
            label="Normal data")
    ax.axhline(pre, color=INK, lw=0.8, ls=":")
    ax.annotate("2018–19 average", (avv.month.iloc[0], pre), xytext=(0, 4), textcoords="offset points", fontsize=8, color=INK)
    ax.set_title("New online adverts per surveyed vacancy, UK, rolling 3 months", loc="left", color=INK)
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    plt.tight_layout(); plt.show()

    display(yearly.rename(columns={"year": "Year", "adverts": "New adverts / month", "vacancies": "Vacancies",
                                   "ratio": "Adverts per vacancy", "months": "Months compared",
                                   "flagged": "Includes estimated months"})
                  .style.format({"New adverts / month": "{:,.0f}", "Vacancies": "{:,.0f}", "Adverts per vacancy": "{:.2f}"})
                  .hide(axis="index"))
    display(Markdown(
        "**Why this can't rule ghost jobs out:** the two series measure different things (new adverts posted in a month "
        "against vacancies open on a day); one role can be advertised several times and duplicates are only partly "
        "removed; recent advert figures are partly estimated by ONS; and the survey depends on employers answering "
        "accurately. A sharper test would compare adverts *open* at a time with *new* ones: if postings were staying up "
        "longer, that would look like stale or never-filled roles."))
''')

md(r'''
## What this can't tell you

- **Vacancies are not hires.** The index measures open roles employers are trying to fill, not people starting jobs,
  and not how long roles stay open. A falling index can mean weaker demand, or that roles are being filled faster.
- **Small moves are noise.** ONS's 95% confidence interval on total vacancies is roughly ±32,000. A change of a point or
  two in the index is within that. The latest month is an early estimate and is usually revised, and every April
  revisions go back about three years.
- **Consecutive months overlap.** The Vacancy Survey is a rolling three-month average, so two consecutive months share
  two-thirds of their data. That is why the headline compares with the previous non-overlapping three months.
- **No regional vacancy data exists.** Regional figures come from online job adverts, which are a different thing:
  - one vacancy can be advertised many times or not at all, and duplicates are only partly removed
  - online adverts over-represent some jobs (office, tech) and under-represent others (trades, casual work)
  - an advert's location can be a head office rather than the workplace
  - the series is not seasonally adjusted and is classed as "in development"
- **Region and sector come from different sources.** The two cuts can't be combined (no "London tech" figure), and they
  can disagree.
- **Agriculture, forestry and fishing are excluded** from the Vacancy Survey, and so are employment agencies' own vacancies.
- **This is not a forecast.** It describes the latest published data and makes no prediction.
''')

md(r'''
## Method and sources

- **Index:** each series is rebased so its average over January–December 2019 = 100. 2019 is the last full year before
  the pandemic, and a whole year averages out any single-month quirks.
- **Headline:** ONS Vacancy Survey total vacancies (AP2Y), seasonally adjusted by ONS. We apply no further adjustment.
- **Sectors:** ONS vacancies by industry (VACS02), seasonally adjusted by ONS.
- **Regions:** ONS Textkernel new online job adverts, not seasonally adjusted; compared year on year.
  Months ONS suppressed are kept as gaps; months ONS partly imputed are flagged.
- **Small sectors** (2019 average under 10,000 vacancies) are shown but not ranked: rounding to the nearest
  thousand makes their percentage changes meaningless.
- **Changes** are percentage changes in the underlying level, so they are the same whether measured on the index or the raw figure.
- **Code and tests:** the whole pipeline is open, and every number in this report is produced by a dbt model with tests.

Contains public sector information licensed under the Open Government Licence v3.0. Source: Office for National Statistics.
''')

code(r'''
display(Markdown(f"<small>Built {pd.Timestamp(summary.loaded_at):%d %b %Y %H:%M} UTC from source set "
                 f"`{summary.source_set}`.</small>"))
con.close()
''')

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"]["title"] = "UK Hiring Index: monthly report"
nb["metadata"]["kernelspec"] = {"name": "uk-hiring-index", "display_name": "Python (uk-hiring-index)", "language": "python"}
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print(f"Wrote {OUT}")
