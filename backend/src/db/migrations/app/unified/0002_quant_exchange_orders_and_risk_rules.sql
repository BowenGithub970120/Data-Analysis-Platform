-- unified.db 增量迁移 0002：实盘订单记录 + 风控规则持久化
-- 配套 ADR-056（执行域资金安全基线）。
-- 对应 ORM：backend/src/db/models/exchange.py::ExchangeOrderORM / RiskRuleORM
--
-- 背景（2026-10-25 架构审计 v2 P0-2）：
--   ① 实盘下单无幂等键 → 重试即重复下单；
--   ② 风控规则只存在于 API 层进程内 dict，且下单路径从不读取 → 配了也不拦；
--   ③ 风控规则全局共享，跨用户可改。
-- 本迁移提供：下单幂等唯一键（account_id, biz_req_no）、按 user_id 隔离的规则存储、
-- 以及订单留痕（审计与日交易计数的数据基础）。
--
-- 说明：unified.db 运行时由 ORM create_all 引导（bootstrap/db_init.py → init_orm_db），
--       本文件是「schema 真相归档」，供 drift 校验与未来接管迁移框架使用；
--       由 scripts/migrate.py --apply --db <data/app/unified.db> 应用，绝不自动执行。

CREATE TABLE IF NOT EXISTS quant_exchange_order (
	id VARCHAR NOT NULL,
	biz_req_no VARCHAR(64) NOT NULL,
	user_id VARCHAR NOT NULL,
	account_id VARCHAR NOT NULL,
	exchange_id VARCHAR(20) NOT NULL,
	symbol VARCHAR(40) NOT NULL,
	side VARCHAR(10) NOT NULL,
	amount FLOAT NOT NULL,
	market_type VARCHAR(20),
	status VARCHAR(20) NOT NULL,
	reject_reason VARCHAR(500),
	is_live INTEGER NOT NULL,
	request_json TEXT,
	response_json TEXT,
	created_at VARCHAR(30) NOT NULL,
	updated_at VARCHAR(30) NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_quant_exchange_order_biz_req ON quant_exchange_order (account_id, biz_req_no);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_order_user_created ON quant_exchange_order (user_id, created_at);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_order_user_id ON quant_exchange_order (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_order_account_id ON quant_exchange_order (account_id);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_order_status ON quant_exchange_order (status);

CREATE TABLE IF NOT EXISTS quant_risk_rule (
	id VARCHAR NOT NULL,
	user_id VARCHAR NOT NULL,
	name VARCHAR(100) NOT NULL,
	rule_type VARCHAR(40) NOT NULL,
	description VARCHAR(500),
	threshold_value FLOAT NOT NULL,
	severity VARCHAR(20) NOT NULL,
	status VARCHAR(20) NOT NULL,
	scope VARCHAR(50) NOT NULL,
	cooldown_seconds INTEGER NOT NULL,
	metadata_json TEXT NOT NULL,
	is_default INTEGER NOT NULL,
	trigger_count INTEGER NOT NULL,
	last_triggered_at VARCHAR(30),
	created_at VARCHAR(30) NOT NULL,
	updated_at VARCHAR(30) NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_quant_risk_rule_user_type ON quant_risk_rule (user_id, rule_type);

CREATE INDEX IF NOT EXISTS ix_quant_risk_rule_user_id ON quant_risk_rule (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_risk_rule_user_status ON quant_risk_rule (user_id, status);
