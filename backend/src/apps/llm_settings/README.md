# LLM Settings（大模型配置）

> 所属域：LLM | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责 LLM Provider 的管理与配置，包括 Provider 类型查询、创建和 API Key 加密存储。

## 目录结构

```
llm_settings/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/llm）
│   ├── crypto.py         — API Key 加密/解密
│   ├── model_prices.py   — 模型定价
│   └── schemas.py        — Pydantic DTO
├── domain/
│   ├── entities.py
│   └── repositories.py   — 仓储接口
├── infrastructure/
│   └── repositories.py   — 仓储实现
└── （无 application 层，controller 直接调用 domain/infra）
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径                      | 说明                         |
| ---- | ------------------------- | ---------------------------- |
| GET  | `/api/llm/provider-types` | 获取可用的 Provider 协议类型 |
| GET  | `/api/llm/providers`      | 获取所有 Provider            |
| POST | `/api/llm/providers`      | 创建 Provider                |

## 数据库表

TODO: 列出本模块使用的主要数据库表
