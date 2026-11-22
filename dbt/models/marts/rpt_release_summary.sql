-- One row describing this run: the headline figure plus provenance, so the
-- report can say exactly what it was built from (and warn loudly on fixtures).
with headline as (
    select *
    from {{ ref('rpt_latest_by_cut') }}
    where cut_type = 'total'
),

provenance as (
    select
        max(source_set) as source_set,
        max(release_date) as latest_source_release_date,
        max(loaded_at) as loaded_at,
        bool_and(source_set = 'fixtures') as is_fixture_data
    from {{ ref('stg_ons__timeseries_metadata') }}
),

registry as (
    select count(*) filter (where not cdid_confirmed) as unconfirmed_series
    from {{ ref('series_registry') }}
)

select
    h.month as reference_month,
    h.index_value as headline_index,
    h.value as headline_vacancies_thousands,
    h.mom_pct,
    h.change_on_3m_pct,
    h.yoy_pct,
    date '{{ var("base_start") }}' as base_start,
    date '{{ var("base_end") }}' as base_end,
    p.source_set,
    p.latest_source_release_date,
    p.loaded_at,
    p.is_fixture_data,
    r.unconfirmed_series
from headline as h
cross join provenance as p
cross join registry as r
