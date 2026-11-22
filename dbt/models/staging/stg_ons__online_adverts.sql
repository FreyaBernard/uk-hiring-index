-- Monthly count of NEW online job adverts by region (Textkernel via ONS).
-- Not seasonally adjusted at source. ONS marks unavailable values '[x]'.
-- Period text is accepted as 2026-09, 2026-09-01, Sep 2026 or September 2026.
with src as (
    select
        trim(period_text) as period_text,
        trim(region) as region_label,
        trim(value_text) as value_text,
        source_file
    from {{ source('raw', 'online_adverts_monthly') }}
)

select
    coalesce(
        try_strptime(period_text, '%Y-%m'),
        try_cast(period_text as date),
        try_strptime(period_text, '%b %Y'),
        try_strptime(period_text, '%B %Y')
    )::date as month,
    period_text,
    region_label,
    try_cast(replace(nullif(value_text, ''), ',', '') as double) as new_adverts,
    case
        when value_text in ('[x]', '[c]', '[z]', '') then 'suppressed'
        when try_cast(replace(value_text, ',', '') as double) is not null then 'published'
    end as value_status,
    value_text,
    source_file
from src
