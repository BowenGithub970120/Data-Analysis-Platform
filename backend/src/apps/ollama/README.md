# Ollama（本地 LLM 服务）

> 所属域：Ollama | 版本：3.0.1 | 最后更新：2026-07-05

## 职责

负责本地 Ollama LLM 服务的管理与调用，包括模型列表查询、聊天（非流式/SSE 流式）和 OpenAI 兼容代理。

## 目录结构

```
ollama/
├── api/
│   ├── controllers.py    — FastAPI 路由（router: /api/ollama）
│   ├── openai_proxy.py   — OpenAI API 兼容代理
│   └── schemas.py        — Pydantic DTO
├── application/
│   └── services.py       — 应用层服务
├── domain/
│   └── entities.py
├── infrastructure/
│   └── repositories.py   — 仓储实现
├── doc_index.py          — 文档索引模块
└── （无 tests/ 目录）
```

## 依赖

TODO: 列出主要的跨模块依赖

## API 端点

| 方法 | 路径                      | 说明                     |
| ---- | ------------------------- | ------------------------ |
| GET  | `/api/ollama/models`      | 获取已安装模型列表       |
| POST | `/api/ollama/chat`        | 发送聊天消息（非流式）   |
| POST | `/api/ollama/chat/stream` | 发送聊天消息（SSE 流式） |

## 数据库表

TODO: 列出本模块使用的主要数据库表
