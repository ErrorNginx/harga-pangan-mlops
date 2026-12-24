"""Gagal kalau salah satu proses Airflow mati, walaupun web server masih menjawab.

Tanpa dag_processor, on_failure_callback tidak dijalankan dan notifikasi hilang diam-diam.
"""

import json
import sys
from urllib.request import urlopen

URL = "http://127.0.0.1:8080/api/v2/monitor/health"
REQUIRED = ("metadatabase", "scheduler", "dag_processor")

with urlopen(URL, timeout=8) as response:
    health = json.load(response)
unhealthy = [name for name in REQUIRED if health[name]["status"] != "healthy"]
sys.exit(f"Tidak sehat: {', '.join(unhealthy)}" if unhealthy else 0)
