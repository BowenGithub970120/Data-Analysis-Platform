# Macro Analysis（宏观分析）

> 所属域：MacroAnalysis | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责宏观经济数据分析与预测，包括 CPI 预测、SARIMAX 模型、Granger 因果检验和季节性因子分析。

## 目录结构

```
macro_analysis/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/macro-analysis）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── dependencies.py   — 应用层依赖注入
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── cpi_forecast_engine.py  — CPI 预测引擎
│   ├── entities.py
│   ├── interfaces.py           — 领域接口
│   └── services.py             — 领域服务
├── infrastructure/
│   ├── cache.py           — 缓存
│   ├── config.py          — 配置管理
│   ├── data_preprocessor.py — 数据预处理
│   ├── engine.py          — 分析引擎
│   ├── evaluator.py       — 模型评估
│   ├── exog_predictor.py  — 外生变量预测
│   ├── forecaster.py      — 预测器
│   ├── granger.py         — Granger 因果检验
│   ├── result_cache.py    — 结果缓存
│   ├── repositories.py    — 仓储实现
│   ├── sarimax.py         — SARIMAX 模型
│   └── spring_factors.py  — 季节性因子
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径                                | 说明         |
| ---- | ----------------------------------- | ------------ |
| POST | `/api/macro-analysis/upload-source` | 上传数据源   |
| GET  | `/api/macro-analysis/data-status`   | 查询数据状态 |

## 数据库表

TODO: 列出本模块使用的主要数据库表
