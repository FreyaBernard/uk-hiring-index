-- Monthly count of NEW online job adverts by region (Textkernel via ONS).
-- Not seasonally adjusted at source; counts are rounded to the nearest 5.
-- Period text is accepted as 2026-09, 2026-09-01, Sep 2026 or September 2026
-- until the real spreadsheet layout has been checked.
select
    coalesce(
        try_strptime(trim(period_text), '%Y-%m'),
        try_cast(trim(period_text) as date),
        try_strptime(trim(period_text), '%b %Y'),
        try_strptime(trim(period_text), '%B %Y')
    )::date as month,
    trim(period_text) as period_text,
    trim(region) as region_label,
    try_cast(replace(nullif(trim(value_text), ''), ',', '') as double) as new_adverts,
    source_file
from {{ source('raw', 'online_adverts_monthly') }}
