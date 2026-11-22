-- Release dates arrive as '17-11-2026' (CSV download) or an ISO timestamp (JSON /data endpoint).
select
    cdid,
    title,
    source_dataset_id,
    unit,
    coalesce(
        try_strptime(release_date_text, '%d-%m-%Y')::date,
        try_cast(left(release_date_text, 10) as date)
    ) as release_date,
    next_release_text,
    important_notes,
    source_file,
    source_set,
    loaded_at
from {{ source('raw', 'ons_timeseries_metadata') }}
