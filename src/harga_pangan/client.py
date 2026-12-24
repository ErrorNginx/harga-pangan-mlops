"""Klien HTTP untuk endpoint tabel harga PIHPS. Baca docs/DATA_SOURCE.md dulu."""

import time
from collections.abc import Callable
from datetime import date
from typing import Any, Self

import httpx

from harga_pangan.config import COMMODITIES, City

URL = "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah"
TIMEOUT_SECONDS = 60
PAUSE_SECONDS = 2
MAX_ATTEMPTS = 4


def is_temporary(response: httpx.Response) -> bool:
    """Terlalu banyak permintaan (429) dan error server (5xx) layak dicoba ulang."""
    return response.status_code == 429 or response.is_server_error


class PihpsClient:
    """Mengambil harga satu kota per permintaan, dengan jeda di antaranya."""

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        # transport dan sleep bisa diganti di tes, supaya tidak ada jaringan dan tidak menunggu.
        self._http = httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS)
        self._sleep = sleep
        self._is_first_request = True

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._http.close()

    def fetch(self, city: City, start: date, end: date) -> dict[str, Any]:
        """Kembalikan respons JSON apa adanya untuk rentang tanggal, termasuk kedua ujungnya."""
        params = {
            "price_type_id": 1,
            "comcat_id": ",".join(COMMODITIES),
            # Satu kota saja: beberapa provinsi sekaligus digabung BI menjadi satu angka.
            "province_id": city.province_id,
            "regency_id": city.regency_id,
            "market_id": "",
            "tipe_laporan": 1,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        }

        for attempt in range(MAX_ATTEMPTS):
            is_last_attempt = attempt == MAX_ATTEMPTS - 1
            self._pause(attempt)
            try:
                response = self._http.get(URL, params=params)
            except httpx.TransportError:
                if is_last_attempt:
                    raise
                continue
            if is_temporary(response) and not is_last_attempt:
                continue
            response.raise_for_status()
            return response.json()

        raise AssertionError("Tidak mungkin sampai di sini")

    def _pause(self, attempt: int) -> None:
        """Jeda 2 detik antar permintaan, lalu 4, 8, dan 16 detik untuk percobaan ulang."""
        if self._is_first_request:
            self._is_first_request = False
            return
        self._sleep(PAUSE_SECONDS * 2**attempt)
