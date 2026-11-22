-- The index: every series rebased so its average over the base period = 100,
-- with month-on-month, three-month and year-on-year changes.
--
-- Changes are looked up by calendar month (self-join), not by row position, so
-- a missing month gives a null change instead of silently comparing the wrong
-- periods. The no_month_gaps test makes sure there are no missing months anyway.
with series as (
    select series_id, source, cut_type, cut_code, cut_label,
           seasonally_adjusted, rolling_three_month, month, value,
           'published' as value_status, unit
    from {{ ref('int_vacancies_monthly') }}
    union all
    select series_id, source, cut_type, cut_code, cut_label,
           seasonally_adjusted, rolling_three_month, month, value,
           value_status, unit
    from {{ ref('int_adverts_monthly') }}
),

-- Months the publisher says are imputed or suppressed (from the source notes).
flags as (
    select
        source,
        flag,
        note,
        cast(month_start as date) as month_start,
        cast(month_end as date) as month_end
    from {{ ref('source_quality_flags') }}
),

base as (
    select
        series_id,
        avg(value) as base_value,
        count(value) as base_months
    from series
    where month between date '{{ var("base_start") }}' and date '{{ var("base_end") }}'
    group by series_id
),

indexed as (
    select
        s.*,
        b.base_value,
        b.base_months,
        100 * s.value / b.base_value as index_value
    from series as s
    left join base as b using (series_id)
)

select
    i.series_id,
    i.source,
    i.cut_type,
    i.cut_code,
    i.cut_label,
    i.seasonally_adjusted,
    i.rolling_three_month,
    i.month,
    i.value,
    i.value_status,
    f.flag as quality_flag,
    f.note as quality_note,
    i.unit,
    i.base_value,
    i.base_months,
    i.index_value,
    100 * (i.value / p1.value - 1) as mom_pct,
    100 * (i.value / p3.value - 1) as change_on_3m_pct,
    100 * (i.value / p12.value - 1) as yoy_pct,
    -- For rolling three-month series, consecutive months share two of their
    -- three months, so ONS compares with the previous non-overlapping period.
    case when i.rolling_three_month
        then 100 * (i.value / p3.value - 1)
        else 100 * (i.value / p1.value - 1)
    end as short_term_change_pct,
    case when i.rolling_three_month then 'on previous 3 months' else 'on previous month' end
        as short_term_change_basis
from indexed as i
left join indexed as p1
    on p1.series_id = i.series_id and p1.month = i.month - interval 1 month
left join indexed as p3
    on p3.series_id = i.series_id and p3.month = i.month - interval 3 month
left join indexed as p12
    on p12.series_id = i.series_id and p12.month = i.month - interval 12 month
left join flags as f
    on f.source = i.source and i.month between f.month_start and f.month_end
