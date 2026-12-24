FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /bin/uv
RUN useradd --create-home app && install -d -o app /app
USER app
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY --chown=app pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY --chown=app README.md ./
COPY --chown=app src ./src
RUN uv sync --locked --no-dev --no-editable --no-cache
EXPOSE 8000
CMD [".venv/bin/uvicorn", "harga_pangan.api:app", "--host", "0.0.0.0", "--port", "8000"]
