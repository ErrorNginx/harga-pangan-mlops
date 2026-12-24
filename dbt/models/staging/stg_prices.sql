select
    city,
    commodity,
    date,
    price
from {{ source('raw', 'prices') }}
