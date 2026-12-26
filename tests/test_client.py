from datetime import date

import httpx
import pytest

from harga_pangan.client import MAX_ATTEMPTS, PihpsClient
from harga_pangan.config import City

BANDUNG = City("Bandung", province_id=12, regency_id=27)
START, END = date(2026, 12, 1), date(2026, 12, 4)
OK = {"data": []}


class FakeServer:
    """Menjawab sesuai urutan dan mencatat permintaan serta jeda, tanpa jaringan."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []
        self.pauses = []
        self.client = PihpsClient(httpx.MockTransport(self._handle), sleep=self.pauses.append)

    def _handle(self, request):
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def fetch(self):
        return self.client.fetch(BANDUNG, START, END)


def test_parameter_permintaan():
    server = FakeServer(httpx.Response(200, json=OK))

    assert server.fetch() == OK
    assert dict(server.requests[0].url.params) == {
        "price_type_id": "1",
        "comcat_id": "cat_7,cat_8",
        "province_id": "12",
        "regency_id": "27",
        "market_id": "",
        "tipe_laporan": "1",
        "start_date": "2026-12-01",
        "end_date": "2026-12-04",
    }


def test_timeout_terpasang():
    server = FakeServer(httpx.Response(200, json=OK))
    server.fetch()

    assert server.requests[0].extensions["timeout"]["read"] == 60


def test_jeda_sebelum_setiap_permintaan():
    server = FakeServer(*[httpx.Response(200, json=OK) for _ in range(3)])
    for _ in range(3):
        server.fetch()

    assert server.pauses == [2, 2, 2]


@pytest.mark.parametrize(
    "failure",
    [httpx.Response(429), httpx.Response(503), httpx.ReadTimeout("x"), httpx.ConnectError("x")],
    ids=["429", "503", "timeout", "koneksi"],
)
def test_gangguan_sementara_dicoba_ulang(failure):
    server = FakeServer(failure, httpx.Response(200, json=OK))

    assert server.fetch() == OK
    assert server.pauses == [2, 4]


@pytest.mark.parametrize(
    ("make_failure", "error"),
    [
        (lambda: httpx.Response(503), httpx.HTTPStatusError),
        (lambda: httpx.ReadTimeout("x"), httpx.ReadTimeout),
    ],
    ids=["503", "timeout"],
)
def test_menyerah_setelah_batas_percobaan(make_failure, error):
    server = FakeServer(*[make_failure() for _ in range(MAX_ATTEMPTS)])

    with pytest.raises(error):
        server.fetch()
    assert len(server.requests) == MAX_ATTEMPTS
    assert server.pauses == [2, 4, 8, 16]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (httpx.Response(404), httpx.HTTPStatusError),
        (httpx.Response(302, headers={"location": "https://example.com"}), httpx.HTTPStatusError),
        (httpx.Response(200, text="<html>pemeliharaan</html>"), ValueError),
    ],
    ids=["404", "redirect", "bukan-json"],
)
def test_error_tetap_langsung_gagal(answer, error):
    server = FakeServer(answer)

    with pytest.raises(error):
        server.fetch()
    assert len(server.requests) == 1
