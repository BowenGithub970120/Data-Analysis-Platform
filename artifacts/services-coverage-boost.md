# Services 层测试覆盖率提升报告

## 概述
Services 层测试覆盖率从 **52.1%** 提升至 **78.7%**，新增 **1109 个覆盖语句**。

## 新增测试文件
| 文件 | 测试数 | 覆盖模块 |
|------|--------|----------|
| `test_analysis_engine_boost.py` | 71 | diagnostics, features, metrics, trend, seasonal |
| `test_insight_models_boost.py` | 46 | 10 个 Insight 模型 + Registry |
| `test_sktime_core_boost.py` | 113 | export, template, catalog, data, analyze, forecast, result, backtest |
| **总计** | **230** | |

## 关键模块覆盖率变化
| 模块 | 之前 | 之后 |
|------|------|------|
| analysis_engine/features | 10% | ~93% |
| analysis_engine/metrics | 29% | 100% |
| analysis_engine/trend | 21% | 100% |
| analysis_engine/seasonal | 26% | ~93% |
| analysis_engine/diagnostics | 18% | 75% |
| insight_models (整体) | 27-57% | 74-87% |
| sktime result | 47% | 85%+ |
| sktime backtest | 18% | 80%+ |

## 全量测试状态
- **4492 passed** / 3 failed (pre-existing) / 17 skipped
- vue-tsc: 0 errors
- ruff: 0 errors

## 技术要点
- DDD 测试模式：`exec + base64 + sys.modules stub → subprocess isolation`
- numpy bool 与 Python bool 不等价：`np.True_ is not True`，需用 `bool()` 包装
- Python 3.10 的 `assertRaises` 不支持 `match=` 参数（3.11+ 才支持）
- `SktimeStore.PREDICTION_REGISTRY` 是 `@property`，不能用 `patch.object` 或 `patch.dict` mock
- 模型 `forecast_step` 签名包含 `monthly_df` 参数

## 剩余低覆盖文件（<70%）
主要是 DB 密集型服务：config.py, factor_service.py, analyze.py, backtest_service.py
需要 SQLite/Supabase 完整环境才能有效测试。
