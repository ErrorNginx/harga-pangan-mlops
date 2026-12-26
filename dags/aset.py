"""Asset: penanda bahwa sesuatu sudah siap. DAG lain bisa menunggunya, tanpa menebak jam."""

from airflow.sdk import Asset

DATA_SIAP = Asset("data_siap")
MODEL_BARU = Asset("model_baru")
ERROR_NAIK = Asset("error_naik")
