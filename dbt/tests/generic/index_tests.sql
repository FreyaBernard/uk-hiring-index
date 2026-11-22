{# Generic tests for the hiring index. Each returns the rows that break the rule. #}

{% test unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}


{% test non_negative(model, column_name) %}
-- Zero is legitimate: ONS rounds to the nearest thousand, so a sector with
-- about 1k vacancies (e.g. mining) can show 0. Negative is never valid.
select *
from {{ model }}
where {{ column_name }} < 0
{% endtest %}


{% test no_month_gaps(model, group_by, month_column) %}
-- Each series must have one row for every month between its first and last.
select
    {{ group_by }},
    min({{ month_column }}) as first_month,
    max({{ month_column }}) as last_month,
    count(*) as months_present,
    datediff('month', min({{ month_column }}), max({{ month_column }})) + 1 as months_expected
from {{ model }}
group by {{ group_by }}
having count(*) <> datediff('month', min({{ month_column }}), max({{ month_column }})) + 1
{% endtest %}


{% test base_period_complete(model, column_name) %}
-- base_months must equal the number of months in the configured base period.
select *
from {{ model }}
where {{ column_name }} is distinct from
    datediff('month', date '{{ var("base_start") }}', date '{{ var("base_end") }}') + 1
{% endtest %}


{% test exactly_one_row(model) %}
select count(*) as n
from {{ model }}
having count(*) <> 1
{% endtest %}
