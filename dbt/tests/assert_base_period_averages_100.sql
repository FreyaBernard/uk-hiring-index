-- By construction each series' index should average exactly 100 over the base
-- period. If it doesn't, the rebasing logic has broken.
select
    series_id,
    avg(index_value) as base_period_mean
from {{ ref('fct_hiring_index_monthly') }}
where month between date '{{ var("base_start") }}' and date '{{ var("base_end") }}'
group by series_id
having abs(avg(index_value) - 100) > 1e-9
