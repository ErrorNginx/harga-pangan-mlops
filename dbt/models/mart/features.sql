-- Satu baris per kota, komoditas, dan tanggal prediksi (`date`).
-- Fitur hanya memakai harga sampai `date`. Hanya `target_price` yang melihat ke depan.
with prices as (
    select
        city,
        commodity,
        date,
        price,
        lag(price) over by_date as price_previous,
        -- Rentang memakai hari kalender, jadi celah data tidak menggeser artinya.
        avg(price) over (by_date range between interval '6 days' preceding and current row) as avg_7d,
        avg(price) over (by_date range between interval '27 days' preceding and current row) as avg_28d,
        min(price) over (by_date range between interval '27 days' preceding and current row) as min_28d,
        max(price) over (by_date range between interval '27 days' preceding and current row) as max_28d
    from {{ ref('stg_prices') }}
    window by_date as (partition by city, commodity order by date)
),

with_lags as (
    select
        p.*,
        -- Kelipatan 7 hari jatuh di hari yang sama. Kosong kalau hari itu tidak ada harga.
        lag_7.price as price_lag_7d,
        lag_14.price as price_lag_14d,
        lag_28.price as price_lag_28d,
        p.date + 7 as target_date,
        target.price as target_price
    from prices as p
    {% for alias, offset in [('lag_7', -7), ('lag_14', -14), ('lag_28', -28), ('target', 7)] %}
    left join {{ ref('stg_prices') }} as {{ alias }}
        on {{ alias }}.city = p.city
        and {{ alias }}.commodity = p.commodity
        and {{ alias }}.date = p.date + ({{ offset }})
    {% endfor %}
),

with_changes as (
    select
        *,
        price::float / price_previous - 1 as change_previous,
        price::float / price_lag_7d - 1 as change_7d,
        price::float / price_lag_14d - 1 as change_14d,
        price::float / price_lag_28d - 1 as change_28d,
        price::float / avg_7d::float - 1 as change_from_avg_7d,
        price::float / avg_28d::float - 1 as change_from_avg_28d,
        price::float / min_28d - 1 as change_from_min_28d,
        price::float / max_28d - 1 as change_from_max_28d
    from with_lags
)

select
    f.*,
    -- Kenaikan di kota lain pada tanggal yang sama bisa menular.
    avg(f.change_7d) over (partition by f.commodity, f.date) as change_7d_all_cities,
    extract(isodow from f.date)::int as day_of_week,
    extract(month from f.target_date)::int as target_month,
    c.days_to_lebaran as target_days_to_lebaran,
    c.is_ramadan as target_is_ramadan,
    (
        select count(*)::int
        from {{ ref('calendar') }} as w
        where w.date > f.date and w.date <= f.target_date and w.is_workday
    ) as workdays_until_target
from with_changes as f
inner join {{ ref('calendar') }} as c on c.date = f.target_date
