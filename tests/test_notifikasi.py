import logging
from types import SimpleNamespace

import httpx
import pytest

import notifikasi

TOKEN = "token-rahasia"


@pytest.fixture
def telegram(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123")

    def answer_with(answer):
        sent = []

        def post(url, **kwargs):
            sent.append((url, kwargs["json"]))
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(notifikasi.httpx, "post", post)
        return sent

    return answer_with


def test_pesan_kegagalan(telegram):
    sent = telegram(httpx.Response(200))
    notifikasi.notify_failure({"dag_run": SimpleNamespace(dag_id="harian", run_id="run-1")})

    [(url, body)] = sent
    assert url == f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    assert body["chat_id"] == "123"
    assert "harian" in body["text"] and "run-1" in body["text"]


@pytest.mark.parametrize(
    "answer", [httpx.Response(401), httpx.ConnectError(f"gagal ke bot{TOKEN}")]
)
def test_gagal_kirim_tidak_error_dan_token_tidak_bocor(telegram, caplog, answer):
    telegram(answer)
    with caplog.at_level(logging.DEBUG):
        assert notifikasi.send_telegram("halo") is False

    assert caplog.records
    assert TOKEN not in caplog.text


def test_tanpa_token_tidak_mengirim(telegram, monkeypatch):
    sent = telegram(httpx.Response(200))
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")

    assert notifikasi.send_telegram("halo") is False
    assert sent == []


def test_pesan_persetujuan(telegram):
    sent = telegram(httpx.Response(200))
    result = {"version": "6", "mae": 4300, "baseline_mae": 4700}
    notifikasi.notify_approval_needed({"ti": SimpleNamespace(xcom_pull=lambda task_ids: result)})

    text = sent[0][1]["text"]
    assert "versi 6" in text and "4300" in text and "4700" in text
