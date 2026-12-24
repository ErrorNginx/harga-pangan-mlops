"""Pemberitahuan lewat bot Telegram saat DAG gagal."""

import logging
import os

import httpx

logger = logging.getLogger(__name__)

# httpx mencatat alamat lengkap, padahal token bot ada di dalam alamatnya.
logging.getLogger("httpx").setLevel(logging.WARNING)


def send_telegram(text: str) -> bool:
    """Kirim pesan. Kegagalan hanya dicatat, supaya tidak menutupi error aslinya."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        logger.warning("Telegram belum diatur, pesan tidak dikirim: %s", text)
        return False
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=10,
        )
    except httpx.HTTPError as error:
        # Hanya jenis errornya, karena pesannya bisa memuat token.
        logger.error("Telegram gagal dihubungi: %s", type(error).__name__)
        return False
    if response.is_error:
        logger.error("Telegram menolak pesan: HTTP %d", response.status_code)
        return False
    return True


def notify_failure(context: dict) -> None:
    """Dipasang sebagai on_failure_callback di DAG, jadi hanya terkirim sekali per run."""
    dag_run = context["dag_run"]
    send_telegram(f"DAG {dag_run.dag_id} gagal\nRun: {dag_run.run_id}\nLog: http://localhost:58080")
