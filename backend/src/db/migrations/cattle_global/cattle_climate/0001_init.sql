-- cattle_global/cattle_climate 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        );

CREATE TABLE grain_futures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            symbol_name TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL,
            UNIQUE(date, symbol)
        );

CREATE TABLE pasture_weather_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            date TEXT NOT NULL,
            temp_mean REAL,
            precip_sum REAL,
            humidity_mean REAL,
            UNIQUE(region, date)
        );

CREATE TABLE pasture_weather_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            temp_mean REAL,
            precip_sum REAL,
            humidity_mean REAL,
            thi_days_gt72 INTEGER DEFAULT 0,
            UNIQUE(region, year, month)
        );

CREATE TABLE pasture_drought_index (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            precip_anomaly REAL,
            temp_anomaly REAL,
            drought_score REAL,
            UNIQUE(region, year, month)
        );

CREATE TABLE "pasture_soil_moisture" (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            soil_moisture REAL,
            evapotranspiration REAL,
            temp REAL,
            UNIQUE(region, year, month)
        );

CREATE TABLE us_pdsi_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            pdsi REAL,
            UNIQUE(state_code, year, month)
        );

CREATE TABLE pasture_spei (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            spei REAL,
            pet REAL,
            water_balance REAL,
            UNIQUE(region, year, month)
        );

CREATE TABLE pasture_weather_125 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            point_id TEXT NOT NULL,
            region TEXT NOT NULL,
            lat REAL,
            lon REAL,
            date TEXT NOT NULL,
            temp_mean REAL,
            temp_max REAL,
            temp_min REAL,
            precip_sum REAL,
            humidity_mean REAL,
            wind_speed REAL,
            thi REAL,
            source TEXT DEFAULT 'open_meteo_era5',
            UNIQUE(point_id, date)
        );

CREATE TABLE wb_pink_sheet (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    commodity_code TEXT NOT NULL,
    commodity_name TEXT NOT NULL,
    value REAL,
    unit TEXT NOT NULL DEFAULT '$/mt',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, commodity_code)
);

CREATE TABLE wasde_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        commodity TEXT NOT NULL,
        region TEXT NOT NULL DEFAULT 'World',
        metric TEXT NOT NULL,
        value REAL,
        unit TEXT,
        UNIQUE(date, commodity, region, metric)
    );

CREATE TABLE _fetch_state (
    source_name TEXT PRIMARY KEY,
    last_fetch_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_date TEXT,
    etag TEXT,
    last_modified TEXT,
    row_count INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE crawl_checkpoint (
                source_name TEXT NOT NULL,
                table_name  TEXT NOT NULL,
                last_key    TEXT,
                last_fetched TEXT NOT NULL,
                total_rows  INTEGER NOT NULL DEFAULT 0,
                extra_state TEXT,
                incremental_column TEXT DEFAULT 'date',
                PRIMARY KEY (source_name, table_name)
            );

CREATE TABLE grace_tws (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    region TEXT NOT NULL,
    date TEXT NOT NULL,
    tws_anomaly_cm REAL,
    uncertainty_cm REAL,
    source TEXT DEFAULT 'GRACE_JPL',
    UNIQUE(region, date)
);

CREATE TABLE "mjo_rmm" ("id" INTEGER PRIMARY KEY AUTOINCREMENT, "year" REAL, "month" REAL, "day" REAL, "omi1" REAL, "omi2" REAL, "amplitude" REAL, UNIQUE("year","month","day"));
