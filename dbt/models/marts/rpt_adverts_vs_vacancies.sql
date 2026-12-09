-- Do online adverts and the Vacancy Survey tell the same story?
--
-- If many adverts were for jobs nobody meant to fill ("ghost jobs"), new adverts
-- would drift upwards relative to the vacancies employers report in the survey.
-- This compares the two, UK-wide, one row per month where both exist.
--
-- To compare like with like, adverts are averaged over the same rolling three
-- months as the survey (the window ending in `month`). The ratio still mixes two
-- different things: NEW adverts posted per month vs vacancies OPEN on a day, so
-- its level means little; the question is whether it trends.
with adverts as (
    select
        a.month,
        a.new_adverts,
        a.value_status
    from {{ ref('stg_ons__online_adverts') }} as a
    inner join {{ ref('region_registry') }} as g
        on a.region_label = g.region_label
    where g.itl1_code = 'UK'
),

adverts_3m as (
    select
        a.month,
        a.new_adverts,
        a.value_status,
        avg(w.new_adverts) as new_adverts_3m_avg,
        count(w.new_adverts) as adverts_months_in_window
    from adverts as a
    left join adverts as w
        on w.month between a.month - interval 2 month and a.month
    group by a.month, a.new_adverts, a.value_status
),

vacancies as (
    select month, value * 1000 as vacancies
    from {{ ref('int_vacancies_monthly') }}
    where series_id = 'VAC_UK'
),

flags as (
    select
        flag,
        cast(month_start as date) as month_start,
        cast(month_end as date) as month_end
    from {{ ref('source_quality_flags') }}
    where source = 'ons_textkernel_online_adverts'
)

select
    v.month,
    v.vacancies,
    a.new_adverts,
    a.new_adverts_3m_avg,
    a.adverts_months_in_window,
    -- Only compare when all three months of adverts are available, so a
    -- suppressed month doesn't quietly turn the average into a two-month one.
    case when a.adverts_months_in_window = 3
        then a.new_adverts_3m_avg / v.vacancies
    end as adverts_per_vacancy,
    -- Any adverts month in the window that ONS imputed or suppressed.
    exists (
        select 1 from flags as f
        where f.month_start <= v.month
          and f.month_end >= v.month - interval 2 month
    ) as window_has_quality_flag
from vacancies as v
inner join adverts_3m as a
    on a.month = v.month
