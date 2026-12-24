-- Join tidak boleh membuang atau menggandakan baris harga.
select *
from (select count(*) as n from {{ ref('stg_prices') }}) as prices
cross join (select count(*) as n from {{ ref('features') }}) as features
where prices.n <> features.n
