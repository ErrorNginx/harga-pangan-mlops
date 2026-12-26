.DEFAULT_GOAL := help
.PHONY: help setup up down ps logs lint format test test-integration backfill harian dbt latih prediksi

help: ## Tampilkan daftar perintah
	@grep -E "^[a-z-]+:.*##" $(MAKEFILE_LIST) | awk -F ":.*## " '{printf "%-18s %s\n", $$1, $$2}'

setup: ## Pasang paket Python, pre-commit, dan buat .env
	uv sync
	uv run pre-commit install
	@test -f .env || (cp .env.example .env && echo "File .env dibuat. Ganti kata sandinya sebelum make up.")

up: ## Nyalakan semua layanan dan tunggu sampai sehat
	docker compose up -d --build --wait --wait-timeout 300

down: ## Matikan layanan, data tetap tersimpan
	docker compose down

ps: ## Status layanan
	docker compose ps

logs: ## Ikuti log semua layanan
	docker compose logs -f --tail=100

lint: ## Cek kode
	uv run ruff check .
	uv run ruff format --check .

format: ## Rapikan kode
	uv run ruff check --fix .
	uv run ruff format .

test: ## Tes cepat, tanpa Docker
	uv run pytest -m "not integration"

test-integration: ## Tes yang butuh layanan menyala
	uv run pytest -m integration -n 4

backfill: ## Ambil semua data dari 2017 (sekali saja, beberapa menit)
	uv run python -m harga_pangan.ingest backfill

harian: ## Ambil ulang 7 hari terakhir
	uv run python -m harga_pangan.ingest harian

dbt: ## Olah data dan jalankan tes kualitas data
	uv run --env-file .env dbt build --project-dir dbt --profiles-dir dbt

latih: ## Bandingkan kandidat model, lalu pakai pemenangnya
	uv run python -m harga_pangan.train semua

prediksi: ## Prediksi dari harga terbaru
	uv run python -m harga_pangan.predict
