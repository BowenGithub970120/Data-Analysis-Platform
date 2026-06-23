-- 融合表创建脚本
-- 2026-05-25: 创建 QuantDinger/Panda Quantflow 融合所需的 9 张表
-- 运行: sqlite3 database/data/unified.db < scripts/create_fusion_tables.sql

-- 1. 工作流定义
CREATE TABLE IF NOT EXISTS quant_workflow (
    id           TEXT PRIMARY KEY,
    user_id      TEXT NOT NULL,
    name         TEXT NOT NULL,
    description  TEXT,
    graph_json   TEXT NOT NULL DEFAULT '{}',
    version      INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now')),
    updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_workflow_user ON quant_workflow(user_id);

-- 2. 工作流运行记录
CREATE TABLE IF NOT EXISTS quant_workflow_run (
    id           TEXT PRIMARY KEY,
    workflow_id  TEXT NOT NULL REFERENCES quant_workflow(id) ON DELETE CASCADE,
    user_id      TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending',
    started_at   TEXT,
    finished_at  TEXT,
    error_msg    TEXT
);
CREATE INDEX IF NOT EXISTS idx_wf_run_wf    ON quant_workflow_run(workflow_id);
CREATE INDEX IF NOT EXISTS idx_wf_run_user  ON quant_workflow_run(user_id);
CREATE INDEX IF NOT EXISTS idx_wf_run_status ON quant_workflow_run(status);

-- 3. 工作流节点输出
CREATE TABLE IF NOT EXISTS quant_workflow_node_output (
    id           TEXT PRIMARY KEY,
    run_id       TEXT NOT NULL REFERENCES quant_workflow_run(id) ON DELETE CASCADE,
    node_id      TEXT NOT NULL,
    output_json  TEXT,
    output_type  TEXT NOT NULL DEFAULT 'json'
);
CREATE INDEX IF NOT EXISTS idx_wf_node_run ON quant_workflow_node_output(run_id);

-- 4. 实验记录
CREATE TABLE IF NOT EXISTS quant_experiment (
    id            TEXT PRIMARY KEY,
    user_id       TEXT NOT NULL,
    strategy_id   TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    config_json   TEXT NOT NULL DEFAULT '{}',
    status        TEXT NOT NULL DEFAULT 'pending',
    result_json   TEXT,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now')),
    finished_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_exp_user     ON quant_experiment(user_id);
CREATE INDEX IF NOT EXISTS idx_exp_strategy ON quant_experiment(strategy_id);
CREATE INDEX IF NOT EXISTS idx_exp_status   ON quant_experiment(status);

-- 5. 实验结果
CREATE TABLE IF NOT EXISTS quant_experiment_result (
    id                   TEXT PRIMARY KEY,
    experiment_id        TEXT NOT NULL REFERENCES quant_experiment(id) ON DELETE CASCADE,
    variant_name         TEXT NOT NULL,
    overrides_json       TEXT NOT NULL DEFAULT '{}',
    backtest_result_json TEXT,
    score_json           TEXT,
    rank                 INTEGER,
    oos_score_json       TEXT
);
CREATE INDEX IF NOT EXISTS idx_exp_result_exp ON quant_experiment_result(experiment_id);

-- 6. 交易所账户
CREATE TABLE IF NOT EXISTS quant_exchange_account (
    id                  TEXT PRIMARY KEY,
    user_id             TEXT NOT NULL,
    exchange_id         TEXT NOT NULL,
    label               TEXT,
    api_key_encrypted   BLOB NOT NULL,
    secret_encrypted    BLOB NOT NULL,
    passphrase_encrypted BLOB,
    is_testnet          INTEGER NOT NULL DEFAULT 0,
    config_json         TEXT NOT NULL DEFAULT '{}',
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_ex_acct_user ON quant_exchange_account(user_id);
CREATE INDEX IF NOT EXISTS idx_ex_acct_exch ON quant_exchange_account(exchange_id);

-- 7. 通知渠道配置
CREATE TABLE IF NOT EXISTS quant_notification_config (
    id            TEXT PRIMARY KEY,
    user_id       TEXT NOT NULL,
    name          TEXT NOT NULL,
    channels_json TEXT NOT NULL DEFAULT '{}',
    targets_json  TEXT NOT NULL DEFAULT '{}',
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_ntf_cfg_user ON quant_notification_config(user_id);

-- 8. 策略-通知绑定
CREATE TABLE IF NOT EXISTS quant_strategy_notification (
    id                      TEXT PRIMARY KEY,
    strategy_id             TEXT NOT NULL,
    notification_config_id  TEXT NOT NULL REFERENCES quant_notification_config(id) ON DELETE CASCADE,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_ntf_strat ON quant_strategy_notification(strategy_id);
CREATE INDEX IF NOT EXISTS idx_ntf_cfg   ON quant_strategy_notification(notification_config_id);

-- 9. 信号日志
CREATE TABLE IF NOT EXISTS quant_signal_log (
    id                      TEXT PRIMARY KEY,
    user_id                 TEXT NOT NULL,
    strategy_id             TEXT NOT NULL,
    strategy_name           TEXT,
    signal_type             TEXT NOT NULL,
    symbol                  TEXT NOT NULL,
    direction               TEXT,
    exchange_id             TEXT,
    order_result_json       TEXT,
    notified_channels_json  TEXT,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_sig_user     ON quant_signal_log(user_id);
CREATE INDEX IF NOT EXISTS idx_sig_strategy ON quant_signal_log(strategy_id);
