-- unified.db 初始迁移（ADR-036 收口快照）
-- 生成方式：对 backend.src.db.Base.metadata 运行 create_all 后，从 sqlite_master
--           原样导出 DDL 并改写为 IF NOT EXISTS（apply 双向安全：空库建表 / 已建库幂等）。
-- 说明：unified.db 当前运行时仍由 ORM create_all 引导（bootstrap/db_init.py ->
--       init_orm_db），本迁移为「schema 真相归档」，供 drift 校验与未来接管迁移框架使用。
--       本文件经 scripts/migrate.py --apply --db <data/app/unified.db> 应用，绝不自动执行。
-- 表数：43  索引数：86（独立 CREATE INDEX，已去重）  视图数：0  （生成于 2026-09-30）

CREATE TABLE IF NOT EXISTS backtest_history (
	id VARCHAR NOT NULL, 
	strategy_id VARCHAR, 
	strategy_name VARCHAR(100) NOT NULL, 
	strategy_type VARCHAR(50) NOT NULL, 
	asset_type VARCHAR(20) NOT NULL, 
	stock_code VARCHAR(20) NOT NULL, 
	stock_name VARCHAR(50) NOT NULL, 
	start_date VARCHAR(20) NOT NULL, 
	end_date VARCHAR(20) NOT NULL, 
	total_return FLOAT NOT NULL, 
	annual_return FLOAT NOT NULL, 
	max_drawdown FLOAT NOT NULL, 
	sharpe_ratio FLOAT NOT NULL, 
	win_rate FLOAT NOT NULL, 
	profit_loss_ratio FLOAT NOT NULL, 
	calmar_ratio FLOAT NOT NULL, 
	returns_json TEXT, 
	equity_curve_json TEXT, 
	timestamps_json TEXT, 
	trades_json TEXT, 
	summary_json TEXT, 
	alpha FLOAT, 
	beta FLOAT, 
	volatility FLOAT, 
	benchmark_symbol VARCHAR(20), 
	benchmark_returns_json TEXT, 
	relative_return FLOAT, 
	note TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS crawl_checkpoint (
	id INTEGER NOT NULL, 
	source_name VARCHAR(50) NOT NULL, 
	table_name VARCHAR(100) NOT NULL, 
	last_key TEXT, 
	last_fetched DATETIME, 
	total_rows INTEGER NOT NULL, 
	extra_state TEXT, 
	incremental_column VARCHAR(50) DEFAULT 'date' NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS crawl_log (
	id INTEGER NOT NULL, 
	source_name VARCHAR(50) NOT NULL, 
	table_name VARCHAR(100) NOT NULL, 
	status VARCHAR(7) NOT NULL, 
	rows_inserted INTEGER NOT NULL, 
	error_message TEXT, 
	started_at DATETIME NOT NULL, 
	completed_at DATETIME, 
	created_at DATETIME NOT NULL, 
	level VARCHAR(20), 
	trace_id VARCHAR(64), 
	duration_ms INTEGER, 
	http_status_code INTEGER, 
	exception_type TEXT, 
	upstream_url TEXT, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS factor_analysis_results (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	factor_id VARCHAR, 
	factor_name VARCHAR(100) NOT NULL, 
	group_cnt INTEGER, 
	period INTEGER, 
	predict_direction INTEGER, 
	preprocess_outlier VARCHAR(20), 
	preprocess_standardize VARCHAR(20), 
	preprocess_neutralize VARCHAR(30), 
	start_date VARCHAR(12), 
	end_date VARCHAR(12), 
	symbol_count INTEGER, 
	date_count INTEGER, 
	ic_mean FLOAT, 
	ic_std FLOAT, 
	ic_ir FLOAT, 
	rank_ic_mean FLOAT, 
	rank_ic_std FLOAT, 
	icir FLOAT, 
	t_stat FLOAT, 
	p_value FLOAT, 
	monotonicity FLOAT, 
	p_ic_positive FLOAT, 
	p_ic_negative FLOAT, 
	ls_annual_return FLOAT, 
	ls_max_drawdown FLOAT, 
	ls_sharpe FLOAT, 
	ic_summary TEXT, 
	group_stats TEXT, 
	ic_decay TEXT, 
	ic_autocorr TEXT, 
	charts_json TEXT, 
	grade VARCHAR(5), 
	notes TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS factor_definitions (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description TEXT, 
	category VARCHAR(50), 
	code_type VARCHAR(20) NOT NULL, 
	code TEXT, 
	direction VARCHAR(10), 
	builtin_name VARCHAR(80), 
	asset_class VARCHAR(20), 
	version INTEGER, 
	tags TEXT, 
	latest_ic_mean FLOAT, 
	latest_icir FLOAT, 
	latest_grade VARCHAR(5), 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS forecast_reconciliation (
	id INTEGER NOT NULL, 
	report_id VARCHAR(64) NOT NULL, 
	algorithm VARCHAR(32) NOT NULL, 
	reconciled_forecasts JSON NOT NULL, 
	reconciled_total FLOAT NOT NULL, 
	scaling_factor FLOAT, 
	ols_weights JSON, 
	mint_cov_matrix JSON, 
	reconciled_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS llm_prompt_templates (
	id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	category VARCHAR(50) NOT NULL, 
	content TEXT NOT NULL, 
	is_builtin INTEGER, 
	sort_order INTEGER, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS llm_providers (
	id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	slug VARCHAR(50) NOT NULL, 
	provider_type VARCHAR(30) NOT NULL, 
	base_url VARCHAR(500) NOT NULL, 
	api_key_encrypted TEXT, 
	default_model VARCHAR(100), 
	extra_headers TEXT, 
	is_enabled INTEGER, 
	sort_order INTEGER, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS llm_usage_logs (
	id INTEGER NOT NULL, 
	provider_slug VARCHAR(50) NOT NULL, 
	provider_name VARCHAR(100) NOT NULL, 
	model VARCHAR(100) NOT NULL, 
	request_type VARCHAR(20) NOT NULL, 
	prompt_tokens INTEGER, 
	completion_tokens INTEGER, 
	latency_ms INTEGER, 
	status VARCHAR(10), 
	error_msg TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS macro_source_data (
	id INTEGER NOT NULL, 
	date VARCHAR(10) NOT NULL, 
	cpi_ring FLOAT, 
	food_ring FLOAT, 
	non_food_ring FLOAT, 
	food_weight FLOAT, 
	pork_weight FLOAT, 
	veg FLOAT, 
	pork FLOAT, 
	sow FLOAT, 
	pig_grain FLOAT, 
	crb FLOAT, 
	crude FLOAT, 
	pmi FLOAT, 
	ppi_consumer FLOAT, 
	agri_input FLOAT, 
	m1 FLOAT, 
	soi FLOAT, 
	coal FLOAT, 
	bond10y FLOAT, 
	food_oil_ring FLOAT, 
	food_meat_ring FLOAT, 
	food_egg_ring FLOAT, 
	food_pork_ring FLOAT, 
	food_veg_ring FLOAT, 
	food_fruit_ring FLOAT, 
	food_aquatic_ring FLOAT, 
	food_grain_ring FLOAT, 
	food_dairy_ring FLOAT, 
	food_tobacco_ring FLOAT, 
	peanut_oil FLOAT, 
	egg_wholesale FLOAT, 
	beef_wholesale FLOAT, 
	veg28 FLOAT, 
	fruit6 FLOAT, 
	aquatic4 FLOAT, 
	meat_weight FLOAT, 
	egg_weight FLOAT, 
	aquatic_weight FLOAT, 
	vegetable_weight FLOAT, 
	fruit_weight FLOAT, 
	oil_weight FLOAT, 
	grain_weight FLOAT, 
	dairy_weight FLOAT, 
	tobacco_weight FLOAT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_macro_source_date UNIQUE (date)
);

CREATE TABLE IF NOT EXISTS market_insight_audit_logs (
	id INTEGER NOT NULL, 
	user_id VARCHAR(80) NOT NULL, 
	action VARCHAR(40) NOT NULL, 
	resource_type VARCHAR(40), 
	resource_id VARCHAR(80), 
	old_value TEXT, 
	new_value TEXT, 
	result VARCHAR(20), 
	error_message TEXT, 
	ip_address VARCHAR(45), 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS market_insight_forecast_versions (
	id INTEGER NOT NULL, 
	version_id VARCHAR NOT NULL, 
	version_label VARCHAR(120), 
	target_month VARCHAR(20), 
	model_name VARCHAR(80), 
	model_mode VARCHAR(20), 
	data_cutoff_date VARCHAR(20), 
	point_forecast FLOAT, 
	lower_bound FLOAT, 
	upper_bound FLOAT, 
	confidence_level FLOAT, 
	backtest_mape FLOAT, 
	sample_size INTEGER, 
	is_autoregressive INTEGER, 
	adopted INTEGER, 
	note TEXT, 
	extra_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30), 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS minerva_price_index (
	id INTEGER NOT NULL, 
	date VARCHAR(10) NOT NULL, 
	index_value FLOAT NOT NULL, 
	spot_price FLOAT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_minerva_date UNIQUE (date)
);

CREATE TABLE IF NOT EXISTS quant_alert_channel_settings (
	id INTEGER NOT NULL, 
	smtp_host VARCHAR(200), 
	smtp_port INTEGER, 
	smtp_user VARCHAR(200), 
	smtp_pass TEXT, 
	smtp_from VARCHAR(200), 
	wechat_webhook TEXT, 
	sms_api_url TEXT, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_channel_settings_singleton CHECK (id = 1)
);

CREATE TABLE IF NOT EXISTS quant_alert_events (
	id VARCHAR NOT NULL, 
	rule_id VARCHAR NOT NULL, 
	severity VARCHAR(20), 
	message TEXT, 
	payload TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	read_at VARCHAR(30), 
	resolved_at VARCHAR(30), 
	PRIMARY KEY (id), 
	FOREIGN KEY(rule_id) REFERENCES quant_alert_rules (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_alert_rules (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	rule_type VARCHAR(30) NOT NULL, 
	condition TEXT NOT NULL, 
	is_active INTEGER, 
	trigger_count INTEGER, 
	last_triggered VARCHAR(30), 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_backtest_comparisons (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	description TEXT, 
	backtest_task_ids_json TEXT, 
	comparison_type VARCHAR(20) NOT NULL, 
	is_public BOOLEAN NOT NULL, 
	is_favorite BOOLEAN NOT NULL, 
	metrics_comparison_json TEXT, 
	equity_comparison_json TEXT, 
	trades_comparison_json TEXT, 
	drawdown_comparison_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_backtest_orders (
	id INTEGER NOT NULL, 
	backtest_id INTEGER NOT NULL, 
	stock_code VARCHAR(20) NOT NULL, 
	side VARCHAR(10) NOT NULL, 
	order_type VARCHAR(10) NOT NULL, 
	price FLOAT, 
	quantity INTEGER NOT NULL, 
	filled_quantity INTEGER, 
	avg_fill_price FLOAT, 
	status VARCHAR(20) NOT NULL, 
	commission FLOAT, 
	pnl FLOAT, 
	created_at VARCHAR(30) NOT NULL, 
	filled_at VARCHAR(30), 
	PRIMARY KEY (id), 
	FOREIGN KEY(backtest_id) REFERENCES quant_backtests (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_backtest_positions (
	backtest_id INTEGER NOT NULL, 
	stock_code VARCHAR(20) NOT NULL, 
	quantity INTEGER NOT NULL, 
	avg_cost FLOAT NOT NULL, 
	current_price FLOAT NOT NULL, 
	realized_pnl FLOAT NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (backtest_id, stock_code), 
	FOREIGN KEY(backtest_id) REFERENCES quant_backtests (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_backtests (
	id INTEGER NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	start_date VARCHAR(20) NOT NULL, 
	end_date VARCHAR(20) NOT NULL, 
	initial_capital FLOAT NOT NULL, 
	commission FLOAT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	final_value FLOAT, 
	total_return FLOAT, 
	annual_return FLOAT, 
	sharpe_ratio FLOAT, 
	max_drawdown FLOAT, 
	max_drawdown_duration INTEGER, 
	win_rate FLOAT, 
	profit_loss_ratio FLOAT, 
	total_trades INTEGER, 
	result_json TEXT, 
	equity_curve_json TEXT, 
	trades_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_exchange_account (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	exchange_id VARCHAR(20) NOT NULL, 
	label VARCHAR(50), 
	api_key_encrypted BLOB NOT NULL, 
	secret_encrypted BLOB NOT NULL, 
	passphrase_encrypted BLOB, 
	is_testnet INTEGER NOT NULL, 
	config_json TEXT NOT NULL, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_experiment (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	strategy_name VARCHAR(100) NOT NULL, 
	config_json TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	result_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	finished_at VARCHAR(30), 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_experiment_result (
	id VARCHAR NOT NULL, 
	experiment_id VARCHAR NOT NULL, 
	variant_name VARCHAR(100) NOT NULL, 
	overrides_json TEXT NOT NULL, 
	backtest_result_json TEXT, 
	score_json TEXT, 
	rank INTEGER, 
	oos_score_json TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(experiment_id) REFERENCES quant_experiment (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_notification_config (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	channels_json TEXT NOT NULL, 
	targets_json TEXT NOT NULL, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_paper_accounts (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	initial_cash FLOAT NOT NULL, 
	current_cash FLOAT NOT NULL, 
	strategy_id VARCHAR, 
	strategy_name VARCHAR, 
	strategy_code TEXT, 
	strategy_params TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_paper_orders (
	id VARCHAR NOT NULL, 
	account_id VARCHAR NOT NULL, 
	symbol VARCHAR(30) NOT NULL, 
	side VARCHAR(10) NOT NULL, 
	order_type VARCHAR(10) NOT NULL, 
	quantity FLOAT NOT NULL, 
	price FLOAT, 
	stop_price FLOAT, 
	status VARCHAR(20) NOT NULL, 
	filled_qty FLOAT, 
	avg_fill_price FLOAT, 
	commission FLOAT, 
	reject_reason TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	filled_at VARCHAR(30), 
	biz_req_no VARCHAR(64), 
	PRIMARY KEY (id), 
	FOREIGN KEY(account_id) REFERENCES quant_paper_accounts (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_paper_positions (
	account_id VARCHAR NOT NULL, 
	symbol VARCHAR(30) NOT NULL, 
	quantity FLOAT NOT NULL, 
	avg_cost FLOAT NOT NULL, 
	realized_pnl FLOAT NOT NULL, 
	last_price FLOAT NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (account_id, symbol), 
	FOREIGN KEY(account_id) REFERENCES quant_paper_accounts (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_signal_log (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	strategy_name VARCHAR(100), 
	signal_type VARCHAR(20) NOT NULL, 
	symbol VARCHAR(30) NOT NULL, 
	direction VARCHAR(10), 
	exchange_id VARCHAR(20), 
	order_result_json TEXT, 
	notified_channels_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_strategies (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description TEXT, 
	code TEXT, 
	params TEXT, 
	asset_class VARCHAR(20), 
	status VARCHAR(20), 
	tags TEXT, 
	template_id VARCHAR, 
	latest_evaluation TEXT, 
	score FLOAT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_strategy_notification (
	id VARCHAR NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	notification_config_id VARCHAR NOT NULL, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(notification_config_id) REFERENCES quant_notification_config (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_strategy_positions (
	strategy_id VARCHAR NOT NULL, 
	symbol VARCHAR(30) NOT NULL, 
	user_id VARCHAR NOT NULL, 
	quantity FLOAT NOT NULL, 
	avg_cost FLOAT NOT NULL, 
	realized_pnl FLOAT NOT NULL, 
	unrealized_pnl FLOAT NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (strategy_id, symbol)
);

CREATE TABLE IF NOT EXISTS quant_strategy_trades (
	id VARCHAR NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	symbol VARCHAR(30) NOT NULL, 
	user_id VARCHAR NOT NULL, 
	trade_type VARCHAR(10) NOT NULL, 
	price FLOAT NOT NULL, 
	amount FLOAT NOT NULL, 
	commission FLOAT NOT NULL, 
	commission_ccy VARCHAR(10), 
	profit FLOAT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_strategy_versions (
	id VARCHAR NOT NULL, 
	strategy_id VARCHAR NOT NULL, 
	version_name VARCHAR(80) NOT NULL, 
	code TEXT, 
	params TEXT, 
	summary TEXT, 
	is_default INTEGER, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(strategy_id) REFERENCES quant_strategies (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_workflow (
	id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description VARCHAR(500), 
	graph_json TEXT NOT NULL, 
	version INTEGER NOT NULL, 
	is_template INTEGER NOT NULL, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS quant_workflow_log (
	id VARCHAR NOT NULL, 
	run_id VARCHAR NOT NULL, 
	node_id VARCHAR, 
	node_type VARCHAR(50), 
	level VARCHAR(10) NOT NULL, 
	message TEXT NOT NULL, 
	timestamp VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(run_id) REFERENCES quant_workflow_run (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_workflow_node_output (
	id VARCHAR NOT NULL, 
	run_id VARCHAR NOT NULL, 
	node_id VARCHAR NOT NULL, 
	output_json TEXT, 
	output_type VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(run_id) REFERENCES quant_workflow_run (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quant_workflow_run (
	id VARCHAR NOT NULL, 
	workflow_id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	started_at VARCHAR(30), 
	finished_at VARCHAR(30), 
	error_msg TEXT, 
	parameters_snapshot TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(workflow_id) REFERENCES quant_workflow (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sktime_bias_reviews (
	review_id VARCHAR NOT NULL, 
	version_id VARCHAR, 
	target_month VARCHAR(20), 
	model_name VARCHAR(120), 
	predicted_value FLOAT, 
	actual_value FLOAT, 
	error_value FLOAT, 
	abs_error_value FLOAT, 
	ape FLOAT, 
	direction VARCHAR(10), 
	root_causes_json TEXT, 
	notes TEXT, 
	improvement_actions_json TEXT, 
	reviewed_at VARCHAR(30), 
	PRIMARY KEY (review_id)
);

CREATE TABLE IF NOT EXISTS sktime_impulse_scenarios (
	id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	model_key VARCHAR(80) NOT NULL, 
	visibility VARCHAR(20), 
	params_json TEXT, 
	user_id VARCHAR, 
	tenant_id VARCHAR, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS sktime_model_records (
	model_id VARCHAR NOT NULL, 
	dataset_name VARCHAR(100) NOT NULL, 
	series_name VARCHAR(100) NOT NULL, 
	model_name VARCHAR(80) NOT NULL, 
	model_label VARCHAR(120), 
	frequency VARCHAR(10), 
	forecast_horizon INTEGER, 
	timestamps_json TEXT, 
	values_json TEXT, 
	best_params_json TEXT, 
	metrics_json TEXT, 
	finance_metrics_json TEXT, 
	params_json TEXT, 
	artifact_path VARCHAR(500), 
	user_id VARCHAR, 
	tenant_id VARCHAR, 
	fitted_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (model_id)
);

CREATE TABLE IF NOT EXISTS sktime_prediction_records (
	prediction_id VARCHAR NOT NULL, 
	model_id VARCHAR NOT NULL, 
	dataset_name VARCHAR(100), 
	series_name VARCHAR(100), 
	horizon INTEGER, 
	prediction_points_json TEXT, 
	confidence_interval_json TEXT, 
	summary_json TEXT, 
	history_json TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (prediction_id)
);

CREATE TABLE IF NOT EXISTS sktime_templates (
	id VARCHAR NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	model_key VARCHAR(80) NOT NULL, 
	params_json TEXT, 
	visibility VARCHAR(20), 
	user_id VARCHAR, 
	tenant_id VARCHAR, 
	created_at VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS sktime_versions (
	id INTEGER NOT NULL, 
	result_id VARCHAR NOT NULL, 
	version_id VARCHAR NOT NULL, 
	version_label VARCHAR(120), 
	target_month VARCHAR(20), 
	data_cutoff_date VARCHAR(20), 
	model_summary_json TEXT, 
	forecast_snapshot_json TEXT, 
	scenario_snapshot_json TEXT, 
	adopted INTEGER, 
	note TEXT, 
	created_at VARCHAR(30) NOT NULL, 
	updated_at VARCHAR(30), 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS idx_bh_created_at ON backtest_history (created_at);

CREATE INDEX IF NOT EXISTS idx_factor_def_category ON factor_definitions (category);

CREATE INDEX IF NOT EXISTS idx_factor_def_user_updated ON factor_definitions (user_id, updated_at);

CREATE INDEX IF NOT EXISTS idx_far_factor_date ON factor_analysis_results (factor_name, start_date, end_date);

CREATE INDEX IF NOT EXISTS idx_far_grade ON factor_analysis_results (grade);

CREATE INDEX IF NOT EXISTS idx_far_user_factor ON factor_analysis_results (user_id, factor_name);

CREATE INDEX IF NOT EXISTS idx_mi_audit_action_time ON market_insight_audit_logs (action, created_at);

CREATE INDEX IF NOT EXISTS idx_mi_audit_user_time ON market_insight_audit_logs (user_id, created_at);

CREATE INDEX IF NOT EXISTS idx_mi_version_created ON market_insight_forecast_versions (created_at);

CREATE INDEX IF NOT EXISTS idx_qbc_user_created ON quant_backtest_comparisons (user_id, created_at);

CREATE INDEX IF NOT EXISTS idx_qbc_user_favorite ON quant_backtest_comparisons (user_id, is_favorite);

CREATE INDEX IF NOT EXISTS idx_qsp_user_updated ON quant_strategy_positions (user_id, updated_at);

CREATE INDEX IF NOT EXISTS idx_qst_strategy_created ON quant_strategy_trades (strategy_id, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_alert_events_rule_created ON quant_alert_events (rule_id, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_backtest_orders_backtest_created ON quant_backtest_orders (backtest_id, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_backtest_orders_backtest_side ON quant_backtest_orders (backtest_id, side);

CREATE INDEX IF NOT EXISTS idx_quant_backtest_orders_stock_status ON quant_backtest_orders (stock_code, status);

CREATE INDEX IF NOT EXISTS idx_quant_backtest_positions_backtest ON quant_backtest_positions (backtest_id);

CREATE INDEX IF NOT EXISTS idx_quant_backtest_positions_stock ON quant_backtest_positions (stock_code);

CREATE INDEX IF NOT EXISTS idx_quant_backtests_created_at ON quant_backtests (created_at);

CREATE INDEX IF NOT EXISTS idx_quant_backtests_status_created ON quant_backtests (status, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_backtests_strategy_status ON quant_backtests (strategy_id, status);

CREATE INDEX IF NOT EXISTS idx_quant_paper_accounts_user_created ON quant_paper_accounts (user_id, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_paper_orders_account_created ON quant_paper_orders (account_id, created_at);

CREATE INDEX IF NOT EXISTS idx_quant_strategies_user_updated ON quant_strategies (user_id, updated_at);

CREATE INDEX IF NOT EXISTS idx_quant_strategy_versions_strategy_created ON quant_strategy_versions (strategy_id, created_at);

CREATE INDEX IF NOT EXISTS idx_sktime_bias_version ON sktime_bias_reviews (version_id);

CREATE INDEX IF NOT EXISTS idx_sktime_model_dataset_fitted ON sktime_model_records (dataset_name, fitted_at);

CREATE INDEX IF NOT EXISTS idx_sktime_pred_model_created ON sktime_prediction_records (model_id, created_at);

CREATE INDEX IF NOT EXISTS idx_sktime_version_result_id ON sktime_versions (result_id);

CREATE INDEX IF NOT EXISTS ix_backtest_history_strategy_id ON backtest_history (strategy_id);

CREATE INDEX IF NOT EXISTS ix_crawl_checkpoint_source_name ON crawl_checkpoint (source_name);

CREATE INDEX IF NOT EXISTS ix_crawl_log_source_name ON crawl_log (source_name);

CREATE INDEX IF NOT EXISTS ix_factor_analysis_results_factor_id ON factor_analysis_results (factor_id);

CREATE INDEX IF NOT EXISTS ix_factor_analysis_results_user_id ON factor_analysis_results (user_id);

CREATE INDEX IF NOT EXISTS ix_factor_definitions_user_id ON factor_definitions (user_id);

CREATE INDEX IF NOT EXISTS ix_forecast_reconciliation_report_id ON forecast_reconciliation (report_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_llm_providers_slug ON llm_providers (slug);

CREATE INDEX IF NOT EXISTS ix_llm_usage_logs_created_at ON llm_usage_logs (created_at);

CREATE INDEX IF NOT EXISTS ix_llm_usage_logs_provider_slug ON llm_usage_logs (provider_slug);

CREATE INDEX IF NOT EXISTS ix_macro_source_data_date ON macro_source_data (date);

CREATE INDEX IF NOT EXISTS ix_market_insight_audit_logs_action ON market_insight_audit_logs (action);

CREATE INDEX IF NOT EXISTS ix_market_insight_audit_logs_user_id ON market_insight_audit_logs (user_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_market_insight_forecast_versions_version_id ON market_insight_forecast_versions (version_id);

CREATE INDEX IF NOT EXISTS ix_minerva_price_index_date ON minerva_price_index (date);

CREATE INDEX IF NOT EXISTS ix_quant_alert_rules_user_id ON quant_alert_rules (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_backtest_comparisons_user_id ON quant_backtest_comparisons (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_backtest_orders_backtest_id ON quant_backtest_orders (backtest_id);

CREATE INDEX IF NOT EXISTS ix_quant_backtest_orders_id ON quant_backtest_orders (id);

CREATE INDEX IF NOT EXISTS ix_quant_backtest_orders_stock_code ON quant_backtest_orders (stock_code);

CREATE INDEX IF NOT EXISTS ix_quant_backtests_id ON quant_backtests (id);

CREATE INDEX IF NOT EXISTS ix_quant_backtests_status ON quant_backtests (status);

CREATE INDEX IF NOT EXISTS ix_quant_backtests_strategy_id ON quant_backtests (strategy_id);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_account_exchange_id ON quant_exchange_account (exchange_id);

CREATE INDEX IF NOT EXISTS ix_quant_exchange_account_user_id ON quant_exchange_account (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_experiment_result_experiment_id ON quant_experiment_result (experiment_id);

CREATE INDEX IF NOT EXISTS ix_quant_experiment_status ON quant_experiment (status);

CREATE INDEX IF NOT EXISTS ix_quant_experiment_strategy_id ON quant_experiment (strategy_id);

CREATE INDEX IF NOT EXISTS ix_quant_experiment_user_id ON quant_experiment (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_notification_config_user_id ON quant_notification_config (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_paper_accounts_user_id ON quant_paper_accounts (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_signal_log_strategy_id ON quant_signal_log (strategy_id);

CREATE INDEX IF NOT EXISTS ix_quant_signal_log_user_id ON quant_signal_log (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategies_user_id ON quant_strategies (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategy_notification_notification_config_id ON quant_strategy_notification (notification_config_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategy_notification_strategy_id ON quant_strategy_notification (strategy_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategy_positions_user_id ON quant_strategy_positions (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategy_trades_strategy_id ON quant_strategy_trades (strategy_id);

CREATE INDEX IF NOT EXISTS ix_quant_strategy_trades_user_id ON quant_strategy_trades (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_log_run_id ON quant_workflow_log (run_id);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_node_output_run_id ON quant_workflow_node_output (run_id);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_run_status ON quant_workflow_run (status);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_run_user_id ON quant_workflow_run (user_id);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_run_workflow_id ON quant_workflow_run (workflow_id);

CREATE INDEX IF NOT EXISTS ix_quant_workflow_user_id ON quant_workflow (user_id);

CREATE INDEX IF NOT EXISTS ix_sktime_bias_reviews_version_id ON sktime_bias_reviews (version_id);

CREATE INDEX IF NOT EXISTS ix_sktime_impulse_scenarios_model_key ON sktime_impulse_scenarios (model_key);

CREATE INDEX IF NOT EXISTS ix_sktime_impulse_scenarios_user_id ON sktime_impulse_scenarios (user_id);

CREATE INDEX IF NOT EXISTS ix_sktime_model_records_dataset_name ON sktime_model_records (dataset_name);

CREATE INDEX IF NOT EXISTS ix_sktime_model_records_model_name ON sktime_model_records (model_name);

CREATE INDEX IF NOT EXISTS ix_sktime_model_records_user_id ON sktime_model_records (user_id);

CREATE INDEX IF NOT EXISTS ix_sktime_prediction_records_model_id ON sktime_prediction_records (model_id);

CREATE INDEX IF NOT EXISTS ix_sktime_templates_model_key ON sktime_templates (model_key);

CREATE INDEX IF NOT EXISTS ix_sktime_templates_user_id ON sktime_templates (user_id);

CREATE INDEX IF NOT EXISTS ix_sktime_versions_result_id ON sktime_versions (result_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_quant_paper_orders_biz_req ON quant_paper_orders (account_id, biz_req_no);
