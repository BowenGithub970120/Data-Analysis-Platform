# Scheduler（定时任务调度）

> 所属域：Scheduler | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责定时任务的统一调度与管理，包括任务的创建、查询和调度引擎。

## 目录结构

```
scheduler/
├── api/
│   └── controllers.py    — FastAPI 路由（router: /api/v1/scheduler，无 schemas.py）
├── application/
│   └── services.py       — 应用层服务
├── domain/
│   └── entities.py
├── infrastructure/
│   ├── repositories.py     — 仓储实现
│   └── scheduler_engine.py — APScheduler 调度引擎
└── tests/
```

## 依赖

- 全局 APScheduler 统一调度

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/scheduler/tasks` | 获取任务列表 |
| GET | `/api/v1/scheduler/tasks/{task_id}` | 获取任务详情 |
| POST | `/api/v1/scheduler/tasks` | 创建任务 |

## 数据库表

TODO: 列出本模块使用的主要数据库表
