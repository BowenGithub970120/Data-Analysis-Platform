# Insight 模块训练结果持久化修复 — 产品需求文档 (PRD)

## 1. 项目信息

| 字段 | 内容 |
| --- | --- |
| Language | 中文 |
| Project Name | insight_persistence_fix |
| 原始需求 | 统一 Insight 模块训练结果的存储逻辑，修复多存储路径混乱、数据一致性风险、版本管理缺失等问题 |

---

## 2. 产品定义

### 2.1 产品目标

1. **单一数据源（Single Source of Truth）**：所有训练结果（预测数据 + 性能指标 + 版本快照）统一持久化到数据库，消除 JSON 文件与内存缓存的多头写入问题。

2. **数据可靠不丢失**：每次训练完成后，完整的预测结果（含分国预测值、模型详情、诊断数据、调和结果）以事务方式写入 DB，支持历史回溯，不受进程重启、JSON 文件损坏等影响。

3. **前端体验不变**：页面刷新后 `/user-state` API 秒开，训练过程中 WebSocket 推送不受影响，`/training-status` 跨刷新可感知训练状态。

### 2.2 用户故事

| # | 故事 |
| --- | --- |
| US-1 | **作为分析师**，我希望每次训练完成后，完整的预测结果（分国预测值、置信区间、模型指标）能安全保存，不会因为刷新页面或后端重启而丢失。 |
| US-2 | **作为分析师**，我希望查看历史训练记录，对比不同时间点的预测版本（如"上周 vs 本周的预测差异"），而不是只能看到最后一次结果。 |
| US-3 | **作为分析师**，我希望即使 `market_insight_user_states.json` 文件损坏或被误删，系统仍能从数据库中恢复我的训练结果。 |
| US-4 | **作为系统管理员**，我希望训练结果的存储有事务保证，多用户并发训练时不会出现数据互相覆盖或写入一半就失败的情况。 |
| US-5 | **作为前端开发者**，我希望 `/user-state` API 的响应速度和数据结构保持不变，不需要因后端存储改造而大幅修改前端代码。 |

---

## 3. 技术规范

### 3.1 需求池

#### P0 — 必须修复（阻塞线上使用）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P0-1 | **训练结果主存储迁移到 DB** | 将 `market_insight_user_states.json` 中的训练结果（modelResults / modelDetailMap / forecastTimelineRows / countryStructureRows / seasonalDecompositionMap / reconciliationResults 等）改为写入 DB 表，JSON 文件降级为仅缓存前端 UI 状态（如筛选条件、图表焦点等非关键配置） |
| P0-2 | **预测版本快照写入 `market_insight_forecast_versions`** | 当前该表 0 rows —— orchestrator 每次训练完成后必须写入一条完整的预测版本快照（含分国预测值、模型指标、置信区间、调和结果），不再只存 `forecastVersion` 元数据 |
| P0-3 | **`/user-state` API 读 DB 优先** | 当前逻辑：内存缓存 → JSON 文件 fallback。修复后：内存缓存 → DB → JSON 文件（JSON 作为最后兜底）。确保 DB 是主数据源 |
| P0-4 | **写入原子性** | 一次训练的所有结果（用户状态 + 预测版本 + 性能日志）在同一事务中写入，避免部分成功部分失败 |

#### P1 — 应该修复（提升可靠性）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P1-1 | **历史版本查询 API** | 新增 `GET /forecast-versions` 支持按时间范围、目标月份筛选历史预测版本，前端可展示"预测历史对比" |
| P1-2 | **JSON 文件容错降级** | 当 DB 不可用时（如连接超时），自动 fallback 到 JSON 文件 + 内存缓存，并在恢复后自动回填 DB |
| P1-3 | **训练结果完整性校验** | 从 DB 读取训练结果时做字段完整性校验，若缺少关键字段则标记为"不完整"并尝试从 JSON 补充 |
| P1-4 | **`model_performance_log` 补全** | 当前仅存 MAPE/MAE/RMSE 等摘要，补充分国指标、数据点数、季节性强度、趋势强度等完整字段 |

#### P2 — 可以优化（体验增强）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P2-1 | **旧 JSON 数据自动迁移** | 系统启动时检测 JSON 文件中有数据但 DB 中无对应记录，自动迁移一次（已有 `_migrate_json_to_sqlite` 函数框架，需补全迁移逻辑） |
| P2-2 | **训练结果过期清理** | 自动清理 N 天前的旧训练结果（保留最近 M 个版本），防止 DB 膨胀 |
| P2-3 | **前端"版本对比"UI** | 在 Insight 页面增加版本历史列表和对比视图，允许选择两个版本做差异对比 |

### 3.2 数据流设计（修复后）

```
┌─────────────────────────────────────────────────────────────────────┐
│                        修复后的数据流向                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  前端触发训练                                                        │
│      │                                                              │
│      ▼                                                              │
│  POST /report ──────────────────────────────────────────────┐       │
│      │                                                       │       │
│      ▼                                                       │       │
│  orchestrator.calculate()                                    │       │
│      │                                                       │       │
│      │  生成 result dict（含所有预测数据）                      │       │
│      │                                                       │       │
│      ▼                                                       │       │
│  ┌─────────────────────────────────────┐                     │       │
│  │         DB 事务写入（原子性）          │                     │       │
│  │                                     │                     │       │
│  │  ① unified.db                       │                     │       │
│  │     └─ market_insight_forecast_     │                     │       │
│  │        versions (预测版本快照)        │                     │       │
│  │                                     │                     │       │
│  │  ② market_insight.db               │                     │       │
│  │     ├─ model_performance_log        │                     │       │
│  │     │  (性能指标 + 扩展字段)          │                     │       │
│  │     └─ market_insight_user_states   │                     │       │
│  │        (NEW: 用户训练结果主表)        │                     │       │
│  │                                     │                     │       │
│  │  ③ 内存缓存 _state_cache            │                     │       │
│  │     (同步更新，保证读取速度)          │                     │       │
│  │                                     │                     │       │
│  │  ④ market_insight_user_states.json │                     │       │
│  │     (降级为仅存 UI 状态，非关键)      │                     │       │
│  └─────────────────────────────────────┘                     │       │
│      │                                                       │       │
│      ▼                                                       │       │
│  WebSocket 推送 ────► 前端实时更新                             │       │
│                                                                     │
│  ═══════════════════════════════════════════════════════════════    │
│                                                                     │
│  页面刷新 / 首次加载                                                │
│      │                                                              │
│      ▼                                                              │
│  GET /user-state                                                    │
│      │                                                              │
│      ├── ① 命中内存缓存 → 直接返回（< 1ms）                          │
│      ├── ② 缓存 miss → 查 DB → 返回 + 回填缓存                       │
│      └── ③ DB 不可用 → 读 JSON → 返回（降级）                        │
│                                                                     │
│  ═══════════════════════════════════════════════════════════════    │
│                                                                     │
│  历史版本查询                                                        │
│      │                                                              │
│      ▼                                                              │
│  GET /forecast-versions?from=...&to=...                             │
│      │                                                              │
│      └── 查 unified.db market_insight_forecast_versions              │
│          → 返回版本列表（含分国预测值、指标、时间等）                    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.3 数据库表设计建议

#### 新增表：`market_insight_user_states`（在 `market_insight.db`）

| 字段                       | 类型        | 说明                                  |
| -------------------------- | ----------- | ------------------------------------- |
| user_id                    | TEXT PK     | 用户标识                              |
| model_results              | TEXT (JSON) | 模型结果 dict（替代 JSON 文件主存储） |
| model_detail_map           | TEXT (JSON) | 模型详情                              |
| forecast_timeline_rows     | TEXT (JSON) | 预测时间线                            |
| country_structure_rows     | TEXT (JSON) | 分国结构                              |
| seasonal_decomposition_map | TEXT (JSON) | 季节性分解                            |
| reconciliation_results     | TEXT (JSON) | 调和结果                              |
| forecast_interval          | TEXT (JSON) | 置信区间                              |
| insight_controls           | TEXT (JSON) | 控制参数                              |
| last_trained_at            | REAL        | 最后训练时间戳                        |
| last_trained_params        | TEXT (JSON) | 最后训练参数                          |
| updated_at                 | TEXT        | 更新时间                              |

#### 增强表：`market_insight_forecast_versions`（在 `unified.db`，已有但空）

当前表结构已存在但缺少 **预测详细数据** 字段。需要新增：

| 新增字段           | 类型        | 说明                                           |
| ------------------ | ----------- | ---------------------------------------------- |
| forecast_data_json | TEXT (JSON) | 完整预测数据（分国预测值、时间线、调和结果等） |
| model_metrics_json | TEXT (JSON) | 各模型指标详情                                 |
| user_id            | TEXT        | 关联用户                                       |

---

## 4. Open Questions（待确认问题）

| # | 问题 | 重要性 |
| --- | --- | --- |
| Q1 | `market_insight.db`（SQLite 直连）和 `unified.db`（SQLAlchemy ORM）是两个独立数据库。用户状态表应该放在哪个库？建议统一到 `unified.db` 走 ORM，但需要评估对现有 `market_insight.db` 直连代码的影响范围 | **高** |
| Q2 | 前端目前通过 `/user-state` 获取的 JSON 结构很大（含 modelResults / modelDetailMap / forecastTimelineRows 等 20+ 字段），改造后是否需要拆分 API（如 `/user-state` 只返回 UI 状态，`/training-results` 返回训练数据）？ | **中** |
| Q3 | 预测版本快照（`forecast_data_json`）预计单条 50-200KB，按月积累可能膨胀到数百 MB。需要确认保留策略：保留最近 N 个版本？还是按时间（如保留 90 天）？ | **中** |
| Q4 | `model_performance_log` 当前用 `UNIQUE(model_key, runtime_config_hash)` 做 upsert，同一配置多次训练会覆盖而非追加。是否需要改为追加模式（保留历史记录）？ | **低** |
| Q5 | JSON 文件在修复后是否还需要保留？建议保留作为 DB 不可用时的降级方案，但需要确认降级策略的具体行为 | **低** |

---

## 5. 成功标准

- [ ] 训练完成后，`market_insight_forecast_versions` 表有新记录写入
- [ ] 删除 `market_insight_user_states.json` 后，`/user-state` 仍能返回完整训练结果（从 DB 读取）
- [ ] 并发两个用户同时训练，各自结果独立不互相覆盖
- [ ] 页面刷新后 `/user-state` 响应时间 ≤ 200ms
- [ ] 可从 DB 查询到最近 10 次训练的历史版本记录
