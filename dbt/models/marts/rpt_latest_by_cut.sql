-- Latest month for each series, ranked within its cut (sector, region) by
-- year-on-year change. Each source has its own latest month: online adverts
-- usually run a month or two ahead of the Vacancy Survey.
with latest as (
    select series_id, max(month) as latest_month
    from {{ ref('fct_hiring_index_monthly') }}
    where value is not null
    group by series_id
)

, flagged as (
    select
        f.*,
        f.base_value >= {{ var('min_base_for_ranking') }} as is_rankable
    from {{ ref('fct_hiring_index_monthly') }} as f
    inner join latest as l
        on f.series_id = l.series_id and f.month = l.latest_month
)

-- Ranks are null for series too small to rank (see var min_base_for_ranking).
select
    *,
    case when is_rankable then rank() over (partition by cut_type, is_rankable order by yoy_pct desc) end
        as yoy_rank_high_to_low,
    case when is_rankable then rank() over (partition by cut_type, is_rankable order by abs(yoy_pct) desc) end
        as yoy_rank_abs,
    case when is_rankable then rank() over (partition by cut_type, is_rankable order by abs(short_term_change_pct) desc) end
        as short_term_rank_abs
from flagged
