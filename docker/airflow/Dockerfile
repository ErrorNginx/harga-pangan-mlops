FROM apache/airflow:3.4.1-python3.12

# LightGBM membutuhkan OpenMP.
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o airflow -g root /opt/harga-pangan
USER airflow

# Kode proyek punya virtualenv sendiri, terpisah dari paket Airflow.
WORKDIR /opt/harga-pangan
ENV UV_LINK_MODE=copy
COPY --chown=airflow:root pyproject.toml uv.lock ./
# Paket dipasang dulu tanpa kode proyek, supaya layer ini tetap dipakai saat kode berubah.
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY --chown=airflow:root README.md ./
COPY --chown=airflow:root src ./src
COPY --chown=airflow:root dbt ./dbt
RUN uv sync --locked --no-dev --no-editable --no-cache

WORKDIR /opt/airflow
