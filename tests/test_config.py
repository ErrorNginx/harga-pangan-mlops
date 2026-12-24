from harga_pangan.config import CITIES, Settings


def test_settings_baca_environment(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "u")
    monkeypatch.setenv("POSTGRES_PASSWORD", "rahasia")
    monkeypatch.setenv("POSTGRES_PORT", "1234")

    settings = Settings(_env_file=None)

    assert settings.postgres_port == 1234
    assert settings.postgres_password.get_secret_value() == "rahasia"
    assert "rahasia" not in repr(settings)


def test_kode_kota_tidak_ganda():
    assert len({c.regency_id for c in CITIES}) == len(CITIES) == 5
