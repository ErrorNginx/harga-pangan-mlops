-- Aman dijalankan berulang kali.
CREATE SCHEMA IF NOT EXISTS raw;

-- Respons asli, supaya data bisa diolah ulang tanpa memanggil situs BI lagi.
CREATE TABLE IF NOT EXISTS raw.pihps_responses (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city text NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    payload jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);

-- Respons yang isinya sama persis tidak disimpan dua kali.
CREATE UNIQUE INDEX IF NOT EXISTS pihps_responses_unique
    ON raw.pihps_responses (city, start_date, end_date, md5(payload::text));

CREATE TABLE IF NOT EXISTS raw.prices (
    city text NOT NULL,
    commodity text NOT NULL,
    date date NOT NULL,
    price integer NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (city, commodity, date)
);

CREATE SCHEMA IF NOT EXISTS predictions;

-- Prediksi yang dibuat pipeline, satu per kota, komoditas, dan tanggal prediksi.
CREATE TABLE IF NOT EXISTS predictions.daily (
    city text NOT NULL,
    commodity text NOT NULL,
    date date NOT NULL,
    target_date date NOT NULL,
    price integer NOT NULL,
    predicted_price integer NOT NULL,
    model_version text NOT NULL,
    predicted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (city, commodity, date)
);

-- Prediksi model evaluasi di periode tes. Diganti seluruhnya setiap kali latihan.
CREATE TABLE IF NOT EXISTS predictions.backtest (
    city text NOT NULL,
    commodity text NOT NULL,
    date date NOT NULL,
    target_date date NOT NULL,
    price integer NOT NULL,
    predicted_price integer NOT NULL,
    PRIMARY KEY (city, commodity, date)
);

CREATE SCHEMA IF NOT EXISTS monitoring;

-- Riwayat pemeriksaan harian. value kosong berarti datanya belum cukup untuk dinilai.
CREATE TABLE IF NOT EXISTS monitoring.checks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    checked_at timestamptz NOT NULL DEFAULT now(),
    name text NOT NULL,
    value double precision,
    threshold double precision NOT NULL,
    is_ok boolean NOT NULL
);
