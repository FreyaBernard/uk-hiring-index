-- ONS Vacancy Survey series used by the index, at monthly reference periods.
-- Rolling three-month averages (the headline ONS measure) are dated by their
-- last month, so '2026 JUL-SEP' becomes 2026-09-01.
select
    r.series_id,
    r.source,
    r.cut_type,
    r.cut_code,
    r.cut_label,
    r.seasonally_adjusted,
    r.rolling_three_month,
    r.cdid_confirmed,
    o.cdid,
    o.reference_month as month,
    o.value,
    m.unit
from {{ ref('stg_ons__timeseries') }} as o
inner join {{ ref('series_registry') }} as r
    on o.cdid = r.cdid
left join {{ ref('stg_ons__timeseries_metadata') }} as m
    on o.cdid = m.cdid
where o.frequency = case when r.rolling_three_month then 'rolling_three_month' else 'monthly' end
  and o.value is not null
