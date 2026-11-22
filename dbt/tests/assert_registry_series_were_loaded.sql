-- Every series listed in the registry must have arrived in this load.
-- A missing file should stop the build, not quietly drop a sector from the report.
select r.cdid, r.series_id
from {{ ref('series_registry') }} as r
left join {{ ref('stg_ons__timeseries_metadata') }} as m
    on r.cdid = m.cdid
where m.cdid is null
