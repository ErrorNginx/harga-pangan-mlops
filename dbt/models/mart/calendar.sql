-- Satu baris per tanggal. Semua isinya sudah diketahui jauh hari, jadi boleh dipakai
-- untuk tanggal yang belum terjadi.
with days as (
    select generate_series('2017-01-01'::date, '2027-12-31'::date, '1 day')::date as date
),

lebaran as (
    select date as lebaran_date
    from {{ ref('holidays') }}
    where name like 'Hari Raya Idul Fitri%'
),

with_lebaran as (
    select
        days.date,
        (select min(lebaran_date) from lebaran where lebaran_date >= days.date) as next_lebaran
    from days
)

select
    d.date,
    h.name as holiday_name,
    extract(isodow from d.date) < 6 and h.date is null as is_workday,
    d.next_lebaran - d.date as days_to_lebaran,
    -- Perkiraan: Ramadan berlangsung 29 atau 30 hari sebelum Lebaran.
    d.next_lebaran - d.date between 1 and 30 as is_ramadan
from with_lebaran as d
left join {{ ref('holidays') }} as h on d.date = h.date
