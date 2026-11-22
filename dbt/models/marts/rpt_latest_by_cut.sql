-- Latest month for each series, ranked within its cut (sector, region) by
-- year-on-year change. Each source has its own latest month: online adverts
-- usually run a month or two ahead of the Vacancy Survey.
with latest as (
    select series_id, max(month) as latest_month
    from {{ ref('fct_hiring_index_monthly') }}
    group by series_id
)

select
    f.*,
    rank() over (partition by f.cut_type order by f.yoy_pct desc) as yoy_rank_high_to_low,
    rank() over (partition by f.cut_type order by abs(f.yoy_pct) desc) as yoy_rank_abs,
    rank() over (partition by f.cut_type order by abs(f.short_term_change_pct) desc) as short_term_rank_abs
from {{ ref('fct_hiring_index_monthly') }} as f
inner join latest as l
    on f.series_id = l.series_id and f.month = l.latest_month
