-- quant_metrics 初始 schema（0001）
--
-- 目标库：data/app/quant_metrics.db（data_class = app）
-- 用途：把每次回测的**标量指标**单独留一份，支撑「历史分位 / 同策略跨期对比」统计。
-- 与 data/app/unified.db::backtest_history 分工：
--   backtest_history = 结果快照（收益曲线 / 交易明细，体积大，只保留最近 500 条）；
--   quant_metric_snapshots = 指标横截面（只存数字，可长期保留）。
-- 依据 ADR-034 联邦原则：多库并存、单一目录，不做跨库 JOIN；本库不并入其他库。
-- schema 由本文件独占定义，业务代码不得建表（ADR-036）。

CREATE TABLE quant_metric_snapshots (
    snapshot_id       TEXT    PRIMARY KEY,
    backtest_id       TEXT    NOT NULL UNIQUE,
    strategy_id       TEXT    NOT NULL DEFAULT '',
    strategy_name     TEXT    NOT NULL DEFAULT '',
    strategy_type     TEXT    NOT NULL DEFAULT '',
    asset_type        TEXT    NOT NULL DEFAULT 'stock',
    stock_code        TEXT    NOT NULL DEFAULT '',
    stock_name        TEXT    NOT NULL DEFAULT '',
    start_date        TEXT    NOT NULL DEFAULT '',
    end_date          TEXT    NOT NULL DEFAULT '',
    total_return      REAL    NOT NULL DEFAULT 0,
    annual_return     REAL    NOT NULL DEFAULT 0,
    max_drawdown      REAL    NOT NULL DEFAULT 0,
    sharpe_ratio      REAL    NOT NULL DEFAULT 0,
    sortino_ratio     REAL    NOT NULL DEFAULT 0,
    calmar_ratio      REAL    NOT NULL DEFAULT 0,
    volatility        REAL    NOT NULL DEFAULT 0,
    alpha             REAL    NOT NULL DEFAULT 0,
    beta              REAL    NOT NULL DEFAULT 0,
    info_ratio        REAL    NOT NULL DEFAULT 0,
    win_rate          REAL    NOT NULL DEFAULT 0,
    profit_loss_ratio REAL    NOT NULL DEFAULT 0,
    relative_return   REAL    NOT NULL DEFAULT 0,
    var95             REAL    NOT NULL DEFAULT 0,
    cvar95            REAL    NOT NULL DEFAULT 0,
    trade_count       INTEGER NOT NULL DEFAULT 0,
    metric_version    TEXT    NOT NULL DEFAULT 'v1',
    created_at        TEXT    NOT NULL
);

CREATE INDEX idx_qms_strategy_created ON quant_metric_snapshots (strategy_id, created_at);

CREATE INDEX idx_qms_stock_created ON quant_metric_snapshots (stock_code, created_at);
