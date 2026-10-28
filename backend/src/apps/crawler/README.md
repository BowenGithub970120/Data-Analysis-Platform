# Crawler（爬虫管理）

> 所属域：Crawler | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责数据爬取任务的管理与执行，包括爬虫状态监控和微信公众号价格数据采集。

## 目录结构

```
crawler/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/crawler）
│   └── schemas.py        — Pydantic DTO
├── application/
│   ├── commands.py       — CQRS 命令定义
│   ├── command_handlers.py
│   ├── queries.py        — CQRS 查询定义
│   └── query_handlers.py
├── domain/
│   ├── entities.py
│   ├── repositories.py   — 仓储接口
│   ├── services.py       — 领域服务
│   └── value_objects.py
├── infrastructure/
│   ├── repositories.py         — 仓储实现
│   └── wechat_price_crawler.py — 微信价格数据爬虫
└── tests/
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径             | 说明             |
| ---- | ---------------- | ---------------- |
| —    | `/api/crawler/*` | 爬虫管理相关端点 |

TODO: 列出具体端点

## 数据库表

TODO: 列出本模块使用的主要数据库表
