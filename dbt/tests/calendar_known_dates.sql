-- Contoh yang bisa dicek manual. Tes lolos kalau tidak ada baris yang keluar.
with expected (date, is_workday, is_ramadan, days_to_lebaran) as (
    values
        ('2026-03-19'::date, false, true, 2),   -- Nyepi, masih Ramadan
        ('2026-03-21'::date, false, false, 0),  -- Lebaran
        ('2026-08-17'::date, false, false, 205), -- Hari Kemerdekaan
        ('2026-08-18'::date, true, false, 204),
        ('2026-08-22'::date, false, false, 200)  -- Sabtu
)

select *
from expected
left join {{ ref('calendar') }} as c using (date)
where
    (expected.is_workday, expected.is_ramadan, expected.days_to_lebaran)
    is distinct from (c.is_workday, c.is_ramadan, c.days_to_lebaran)
