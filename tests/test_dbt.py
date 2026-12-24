import pytest

pytestmark = pytest.mark.integration


def insert_price(conn, price):
    query = "INSERT INTO raw.prices (city, commodity, date, price) VALUES (%s, %s, %s, %s)"
    conn.execute(query, ("Bandung", "Cabai Merah", "2026-12-03", price))
    conn.commit()


def build_staging(run_dbt):
    # cautious: lewati tes yang juga butuh model lain di luar stg_prices.
    return run_dbt("build", "--select", "stg_prices", "--indirect-selection", "cautious")


def test_harga_wajar_lolos(conn, run_dbt):
    insert_price(conn, 50_000)
    result = build_staging(run_dbt)

    assert result.returncode == 0, result.stdout


def test_harga_tidak_wajar_ditolak(conn, run_dbt):
    insert_price(conn, 50)
    result = build_staging(run_dbt)

    assert result.returncode == 1
    assert "between_stg_prices_price" in result.stdout
