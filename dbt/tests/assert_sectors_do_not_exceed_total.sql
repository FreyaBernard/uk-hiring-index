-- Sector vacancies are parts of the UK total, so in any month they cannot sum
-- to more than it. Catches unit mix-ups (thousands vs counts) and wrong CDIDs.
-- ONS rounds each series to the nearest thousand, so 18 sections can overshoot
-- the total by up to 9k; allow 2%.
with sectors as (
    select month, sum(value) as sector_sum
    from {{ ref('fct_hiring_index_monthly') }}
    where cut_type = 'sector' and source = 'ons_vacancy_survey'
    group by month
),

total as (
    select month, value as total_value
    from {{ ref('fct_hiring_index_monthly') }}
    where cut_type = 'total'
)

select s.month, s.sector_sum, t.total_value
from sectors as s
inner join total as t using (month)
where s.sector_sum > t.total_value * 1.02
