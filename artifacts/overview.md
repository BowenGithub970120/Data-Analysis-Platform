# 下一步建议完成总结

## TL;DR
完成上次交付的 3 条下一步建议：pmdarima 安装解锁 ARIMA/SARIMA + 新模型专项测试 + 桥接器扩展。

## 完成内容

### 1. pmdarima 安装解锁 ARIMA/SARIMA
- 安装 `pmdarima 2.1.1`，Sktime 注册器自动发现 ARIMA 和 SARIMA 模型
- 验证 ARIMA/SARIMA 的 fit→predict 链路正常

### 2. SktimeBridgeModel 扩展
- `_AVAILABLE_SKTIME_MODELS` 新增 ARIMA 和 SARIMA 选项
- `get_param_schema()` 新增「ARIMA/SARIMA 参数」组（arima_seasonal / arima_sp）
- `_build_model_params()` 新增 ARIMA 参数处理逻辑
- 桥接 backtest + forecast_step 均验证通过

### 3. VAR 模型修复
- `fittedvalues[:, 0]` → `fittedvalues.iloc[:, 0].values`（pandas 新版索引兼容）
- `_VarForecaster` 补入 `endog_data`，`forecast(y, steps)` 参数完整

### 4. 新模型专项测试（32 项）
- `backend/tests/test_new_models_v2.py`：覆盖 TBATS / VAR / ARIMA / SARIMA / XGBoost回归 / 异常检测 / SktimeBridge ARIMA桥接
- 每个模型验证：注册器发现 + fit/predict + param_schema + scenario_tags + 特有功能
- 32 passed / 2 skipped（TBATS 因 numpy>=2 限制）

### 5. 依赖安装
- pmdarima 2.1.1 ✅
- tbats ✅（但运行时需 numpy<2，当前 numpy 2.2.6 限制 TBATS 实例化）
- xgboost 3.2.1（之前已安装）

## 验证结果
- **ruff**: 0 errors ✅
- **pytest**: 3027 passed / 0 failed / 14 skipped ✅
- **Sktime 注册器**: 14 模型（naive, theta, ets, holt_winters, croston, linear_reduction, rf_reduction, tbats, var, sarima, arima, prophet）
- **Insight 注册器**: 11 模型（含 sktime_bridge ARIMA/SARIMA 桥接）

## 已知限制
- TBATS 需要 numpy<2，当前环境 numpy 2.2.6 → TBATS 实例化被跳过（注册器仍发现但不影响其他模型）
