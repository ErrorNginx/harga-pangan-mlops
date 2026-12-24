-- View, supaya error langsung terisi begitu harga sebenarnya masuk.
{{ config(materialized='view') }}

with predictions as (
    select 'harian' as source, city, commodity, date, target_date, price, predicted_price, model_version
    from {{ source('predictions', 'daily') }}
    union all
    select 'backtest', city, commodity, date, target_date, price, predicted_price, 'backtest'
    from {{ source('predictions', 'backtest') }}
)

select
    p.*,
    actual.price as actual_price,
    abs(actual.price - p.predicted_price) as model_error,
    abs(actual.price - p.price) as baseline_error
from predictions as p
inner join {{ ref('stg_prices') }} as actual
    on actual.city = p.city
    and actual.commodity = p.commodity
    and actual.date = p.target_date
