-- cattle_global/cattle_usa 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE usda_weekly_meat_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crawled_at TEXT,
    week_ending TEXT,
    report_date TEXT,
    beef_million_lbs REAL,
    pork_million_lbs REAL,
    red_meat_total_million_lbs REAL,
    raw_report TEXT
, cattle_slaughter_head INTEGER DEFAULT 0);

CREATE TABLE fetch_state (
        source      TEXT,
        dataset     TEXT,
        slice_key   TEXT,
        completed   INTEGER DEFAULT 0,
        row_count   INTEGER DEFAULT 0,
        updated_at  TEXT, last_data_date TEXT DEFAULT '',
        PRIMARY KEY (source, dataset, slice_key)
    );

CREATE TABLE ers_feed_grains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commodity TEXT NOT NULL,
    metric TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    value REAL,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(commodity, metric, year)
);

CREATE TABLE ers_livestock_outlook (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    metric TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    quarter TEXT DEFAULT '',
    value REAL,
    is_forecast INTEGER NOT NULL DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(category, metric, year, quarter)
);

CREATE TABLE us_drought_monitor (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_start TEXT NOT NULL,
    week_end TEXT NOT NULL,
    drought_level TEXT NOT NULL,
    area_pct REAL NOT NULL,
    area_sqmi REAL DEFAULT 0,
    total_area_pct REAL DEFAULT 0,
    population_affected INTEGER DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(week_start, drought_level)
);

CREATE TABLE nass_cattle_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'ANNUAL',
    period_desc TEXT NOT NULL DEFAULT 'YEAR',
    commodity_desc TEXT NOT NULL DEFAULT 'CATTLE',
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL,
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
);

CREATE TABLE nass_cold_storage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'MONTHLY',
    period_desc TEXT NOT NULL,
    commodity_desc TEXT NOT NULL,
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL DEFAULT 'STORAGE',
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
);

CREATE TABLE mars_boxed_beef (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2454',
    slug_name TEXT NOT NULL DEFAULT 'LM_XB459',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    cutout_name TEXT NOT NULL,
    cutout_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'cutout_value',
    price_dollars_per_cwt REAL,
    load_count INTEGER DEFAULT 0,
    change_prev_day REAL,
    change_week_ago REAL,
    change_year_ago REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), source TEXT,
    UNIQUE(report_date, cutout_name, price_type)
);

CREATE TABLE mars_feeder_cattle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2907',
    slug_name TEXT NOT NULL DEFAULT 'LM_CT180',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    state TEXT NOT NULL DEFAULT '',
    weight_class TEXT NOT NULL,
    price_type TEXT NOT NULL DEFAULT 'weighted_avg',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_week_ago REAL,
    change_year_ago REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), source TEXT,
    UNIQUE(report_date, state, weight_class, price_type)
);

CREATE TABLE mars_weekly_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2449',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), source TEXT,
    UNIQUE(report_date, species, category)
);

CREATE TABLE mars_feedlot_cost (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2494',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    cost_type TEXT NOT NULL DEFAULT '',
    cost_category TEXT NOT NULL DEFAULT '',
    cost_dollars_per_head REAL,
    cost_dollars_per_cwt REAL,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), source TEXT,
    UNIQUE(report_date, cost_type, cost_category)
);

CREATE TABLE nass_crop_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            commodity TEXT NOT NULL,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            week_ending TEXT,
            stage TEXT NOT NULL,
            value REAL,
            UNIQUE(commodity, state_code, year, week_ending, stage)
        );

CREATE TABLE _downloaded_files (
            source_key TEXT PRIMARY KEY,
            url TEXT,
            local_path TEXT,
            file_size INTEGER,
            downloaded_at TEXT,
            status TEXT
        );

CREATE TABLE ams_lmr_cattle_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL,
    report_end_date TEXT,
    published_at TEXT,
    category TEXT NOT NULL DEFAULT '',
    quality_grade TEXT NOT NULL DEFAULT '',
    weight_range TEXT NOT NULL DEFAULT '',
    trade_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'weighted_avg',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    avg_weight_lbs REAL,
    avg_dress_pct REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, report_slug, category, quality_grade, weight_range, trade_type)
);

CREATE TABLE ams_lmr_boxed_beef (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    report_end_date TEXT,
    published_at TEXT,
    cutout_name TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    cut_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'cutout_value',
    price_dollars_per_cwt REAL,
    load_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, cutout_name, quality_grade, price_type)
);

CREATE TABLE nass_cattle_on_feed (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'ANNUAL',
    period_desc TEXT NOT NULL DEFAULT 'YEAR',
    commodity_desc TEXT NOT NULL DEFAULT 'CATTLE',
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL,
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
);

CREATE TABLE nass_pasture_condition (
            state_code TEXT,
            state_name TEXT,
            week_ending TEXT,
            condition_class TEXT,
            condition_pct REAL,
            year INTEGER,
            data_type TEXT,
            inserted_at TEXT DEFAULT (datetime('now')),
            UNIQUE(state_code, week_ending, condition_class)
        );

CREATE TABLE cftc_cot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date TEXT NOT NULL,
            commodity_code TEXT NOT NULL,
            commodity_name TEXT,
            report_type TEXT NOT NULL DEFAULT 'FutOnly',
            source_report TEXT NOT NULL DEFAULT 'disaggregated',
            prod_merc_long REAL,
            prod_merc_short REAL,
            managed_money_long REAL,
            managed_money_short REAL,
            managed_money_spread REAL,
            other_rept_long REAL,
            other_rept_short REAL,
            total_long REAL,
            total_short REAL,
            open_interest REAL,
            change_oi REAL,
            conc_gross_le4_long REAL,
            conc_gross_se4_short REAL,
            UNIQUE(report_date, commodity_code, report_type, source_report)
        );

CREATE TABLE fas_gats_beef_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    reporter_code TEXT NOT NULL,
    partner_code TEXT NOT NULL,
    hs_code TEXT NOT NULL,
    hs_desc TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'export',
    value_usd REAL,
    quantity_kg REAL,
    quantity_unit TEXT DEFAULT 'KG',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), reporter_name TEXT DEFAULT '', partner_name_en TEXT DEFAULT '', partner_name_cn TEXT DEFAULT '', source TEXT, source_detail TEXT,
    UNIQUE(date, reporter_code, partner_code, hs_code, flow)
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

CREATE TABLE exchange_rate (
    year INTEGER PRIMARY KEY,
    rate REAL NOT NULL,
    updated_at TEXT
);

CREATE TABLE usda_lmprs_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    report_begin_date TEXT NOT NULL,
    report_end_date TEXT,
    price_dollars_per_cwt REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_type, report_begin_date)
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

CREATE TABLE ams_lmr_sections (
    section_slug TEXT NOT NULL PRIMARY KEY,
    display_name TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    needs_review INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE ams_lmr_boxed_beef_cuts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    section_name TEXT NOT NULL DEFAULT '',
    section_slug TEXT NOT NULL DEFAULT '',
    cut_description TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    price_dollars_per_cwt REAL,
    price_range_low REAL,
    price_range_high REAL,
    number_trades INTEGER DEFAULT 0,
    total_pounds INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, section_slug, cut_description, quality_grade)
);

CREATE UNIQUE INDEX idx_weekly_week_ending ON usda_weekly_meat_production(week_ending);

CREATE INDEX idx_sections_display ON ams_lmr_sections(display_name);

CREATE INDEX idx_sections_report ON ams_lmr_sections(report_slug);

CREATE INDEX idx_cuts_section_slug ON ams_lmr_boxed_beef_cuts(section_slug);

CREATE INDEX idx_cuts_section_name ON ams_lmr_boxed_beef_cuts(section_name);
