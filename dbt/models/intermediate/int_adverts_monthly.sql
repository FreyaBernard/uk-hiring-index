-- New online job adverts by ITL1 region, one row per region per month.
-- These are NOT seasonally adjusted: compare a month with the same month a
-- year earlier, not with the month before.
-- Months ONS suppressed are kept with a null value so the series has no gaps
-- and changes against them come out null rather than comparing the wrong months.
select
    'ADV_' || g.itl1_code as series_id,
    'ons_textkernel_online_adverts' as source,
    'region' as cut_type,
    g.itl1_code as cut_code,
    a.region_label as cut_label,
    false as seasonally_adjusted,
    false as rolling_three_month,
    a.month,
    a.new_adverts as value,
    a.value_status,
    'New adverts (count)' as unit
from {{ ref('stg_ons__online_adverts') }} as a
inner join {{ ref('region_registry') }} as g
    on a.region_label = g.region_label
where g.role = 'region'
