-- One row per ONS observation with the period label parsed.
-- Label formats seen in ONS time series CSVs:
--   '2024'          annual
--   '2024 Q3'       quarterly
--   '2024 SEP'      single month
--   '2024 JUL-SEP'  rolling three months; dated by its LAST month, which is how
--                   ONS refers to it ("July to September 2024").
--   '2024 NOV-JAN'  the year is the window's FIRST month (checked against AP2Y,
--                   Nov 2026: '2001 NOV-JAN' sits between '2001 OCT-DEC' and
--                   '2001 DEC-FEB'), so this window ends in January 2025.
with src as (
    select
        cdid,
        trim(period_label) as period_label,
        nullif(trim(value_text), '') as value_text,
        source_file
    from {{ source('raw', 'ons_timeseries_observations') }}
),

parsed as (
    select
        *,
        case
            when regexp_matches(period_label, '^\d{4}$') then 'annual'
            when regexp_matches(period_label, '^\d{4} Q[1-4]$') then 'quarterly'
            when regexp_matches(period_label, '^\d{4} [A-Z]{3}$') then 'monthly'
            when regexp_matches(period_label, '^\d{4} [A-Z]{3}-[A-Z]{3}$') then 'rolling_three_month'
        end as frequency,
        cast(left(period_label, 4) as integer) as label_year,
        -- last month named in the label, e.g. 'SEP' from '2024 JUL-SEP'
        case when length(period_label) >= 8 then right(period_label, 3) end as end_month_abbrev,
        case when length(period_label) = 12 then substr(period_label, 6, 3) end as start_month_abbrev
    from src
)

select
    cdid,
    period_label,
    frequency,
    case
        when frequency = 'monthly'
            then strptime(label_year::varchar || '-' || end_month_abbrev || '-01', '%Y-%b-%d')::date
        when frequency = 'rolling_three_month'
            then (
                strptime(label_year::varchar || '-' || start_month_abbrev || '-01', '%Y-%b-%d')
                + interval 2 month
            )::date
        when frequency = 'quarterly'
            then make_date(label_year, cast(right(period_label, 1) as integer) * 3, 1)
        when frequency = 'annual'
            then make_date(label_year, 12, 1)
    end as reference_month,
    try_cast(value_text as double) as value,
    value_text,
    source_file
from parsed
