# market_sktime_service.py 拆分计划

## 概述

- **原文件**: `backend/services/market_sktime_service.py`
- **原行数**: 2415 行
- **拆分后**: 15个子模块 + Facade

## 拆分后的目录结构

```
backend/services/market_sktime/
├── __init__.py           ✅ 统一导出 + 依赖注入
├── registry.py           ✅ 全局注册表、ModelRecord
├── catalog.py            ✅ 模型目录服务
├── data.py               ✅ 数据获取服务
├── analyze.py            ✅ 分析任务服务（核心analyze方法）
├── forecast.py           ✅ 训练/预测服务
├── impulse.py            ✅ 脉冲响应分析
├── result.py             ✅ 结果/版本/偏差审查
├── task.py               ✅ 任务管理
├── template.py           ✅ 模板/场景管理
├── recommend.py          ✅ 概览/推荐
├── export.py             ✅ 导出服务（CSV/Excel）
├── backtest.py           ✅ 滚动回测
├── diagnostics.py        ✅ 残差诊断/季节分解
└── utils.py              ✅ 工具函数
```

## 方法映射表

### 已拆分 ✅

| 方法 | 目标模块 | 状态 |
|------|---------|------|
| `get_model_catalog` | catalog.py | ✅ |
| `get_model_list` | catalog.py | ✅ |
| `get_model_schema` | catalog.py | ✅ |
| `get_health_status` | catalog.py | ✅ |
| `get_market_data` | data.py | ✅ |
| `get_project_series` | data.py | ✅ |
| `preview_project_series` | data.py | ✅ |
| `test_project_source` | data.py | ✅ |
| `submit_analyze_task` | analyze.py | ✅ |
| `preprocess_series` | analyze.py | ✅ |
| `analyze` | analyze.py | ✅ |
| `train_model` | forecast.py | ✅ |
| `predict` | forecast.py | ✅ |
| `build_forecast_interval_payload` | forecast.py | ✅ |
| `build_default_scenarios` | forecast.py | ✅ |
| `impulse_analysis` | impulse.py | ✅ |
| `get_result` | result.py | ✅ |
| `build_chart_payload` | result.py | ✅ |
| `build_version_payloads` | result.py | ✅ |
| `list_versions` | result.py | ✅ |
| `update_version` | result.py | ✅ |
| `build_bias_reviews` | result.py | ✅ |
| `list_bias_reviews` | result.py | ✅ |
| `update_bias_review` | result.py | ✅ |
| `export_result_artifact` | export.py | ✅ |
| `get_task` | task.py | ✅ |
| `list_templates` | template.py | ✅ |
| `list_impulse_scenarios` | template.py | ✅ |
| `save_impulse_scenario` | template.py | ✅ |
| `save_template` | template.py | ✅ |
| `get_overview` | recommend.py | ✅ |
| `recommend_models_by_scenario` | recommend.py | ✅ |
| `build_backtest_windows` | backtest.py | ✅ |
| `build_backtest_summary` | backtest.py | ✅ |
| `build_diagnostics_summary` | diagnostics.py | ✅ |
| `build_seasonal_decomposition_summary` | diagnostics.py | ✅ |

## 架构说明

### Facade 模式

`market_sktime_service.py` 作为 Facade 入口：

```python
from backend.services.market_sktime_service import MarketSktimeService

# 使用方式不变
service = MarketSktimeService()
result = service.analyze(...)
```

### 依赖注入

`__init__.py` 中管理服务间的依赖注入：

```python
# utils 是基础服务
_utils = SktimeUtilsService()

# forecast 依赖 utils
_forecast = SktimeForecastService(_registry, _utils)

# backtest 依赖 forecast
_backtest = SktimeBacktestService(_forecast)

# analyze 依赖多个服务
_analyze._forecast_service = _forecast
_analyze._recommend_service = _recommend
# ...
```

## 文件大小对比

| 文件 | 行数 |
|------|------|
| 原文件 (original) | 2415 |
| market_sktime_service.py (Facade) | ~400 |
| 各子模块 | 100-400 |

## 拆分原则

1. **单一职责**: 每个子模块专注于一个功能域
2. **依赖注入**: 通过构造函数或属性注入依赖，避免循环导入
3. **懒加载**: 子服务延迟初始化，提高启动性能
4. **向后兼容**: Facade 提供与原接口完全一致的 API

## 完成状态

- [x] Phase 1: 核心模块
  - [x] registry.py
  - [x] catalog.py
  - [x] data.py
  - [x] analyze.py
  - [x] forecast.py

- [x] Phase 2: 结果管理
  - [x] result.py
  - [x] task.py
  - [x] recommend.py
  - [x] template.py

- [x] Phase 3: 扩展功能
  - [x] impulse.py
  - [x] export.py
  - [x] backtest.py
  - [x] diagnostics.py
  - [x] utils.py

- [x] Facade 层
  - [x] __init__.py
  - [x] market_sktime_service.py

## 验证结果（2026-05-01）

✅ 所有子模块语法验证通过（14/14）
✅ Facade 导入成功
✅ 依赖注入正常工作
✅ 递归问题已修复（analyze 方法）

## 后续任务

### P1/P2 待处理
- [ ] api/ 目录按业务域分组（命名冲突问题，暂缓）
- [ ] 测试覆盖率提升
