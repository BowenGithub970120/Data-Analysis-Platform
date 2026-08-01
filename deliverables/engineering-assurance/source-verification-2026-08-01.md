# E2E 审计审查报告 — 逐行源码验证

**日期**：2026-08-01 **工作流**：工作流 1（全面代码审查）扩展 — 逐行源码验证 **参与成员**：Cody（代码审查师）、Archi（架构师） **验证范围**：上一轮 `e2e-audit-review-2026-08-01.md` 中的 10 项关键结论

---

## 📌 TL;DR（执行摘要）

- 10 项结论中：✅ **4 项验证通过**，❌ **4 项验证不通过（被否定）**，⚠️ **2 项部分成立但严重程度被高估**
- 上一轮报告在 V1（SQL注入）、V5（WS认证）、V7（DB备份）、V8（适配器抽象）四项上**误判**
- 真正需要关注的实际风险：V2（upsert_raw 竞态条件）、V4（router.py:356 裸 create_task）、V6（JobManager 僵尸 job）
- 上一轮整体评级 🔴 不通过 → 建议修正为 🟡 有条件通过（功能完整但非功能层面有债）

---

## 🎯 核心结论卡片

| 项目         | 内容                                       |
| ------------ | ------------------------------------------ |
| 整体评级     | 🟡 有条件通过（修正后）                    |
| 验证通过     | 4 项（V2部分/V4部分/V6/V9/V10）            |
| 验证不通过   | 4 项（V1/V5/V7/V8）                        |
| 上一轮误判率 | 40%（4/10 被完全否定）                     |
| 实际阻塞项   | 3 项（竞态条件、裸 create_task、僵尸 job） |

---

## 🔍 逐项验证结果

### V1: upsert_raw() SQL 注入风险 — ❌ 验证不通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `backend/src/apps/crawler/cattle_global/infrastructure/db/global_psd_repository.py` |
| **行号** | 105-207 |
| **验证人** | Cody |
| **验证结论** | ❌ 不通过 — 上一轮报告误判 |
| **实际代码** | 所有 SQL 使用 `?` 参数化占位符，表名 `psd_raw` 硬编码，列名全部硬编码在 SQL 中。`commodity_code` 虽来自外部，但通过 `?` 传入，非字符串拼接 |
| **影响** | 无实际安全风险，可从行动清单中移除 |

### V2: upsert_raw() 竞态条件 — ⚠️ 部分成立

| 维度 | 详情 |
| --- | --- |
| **文件** | `global_psd_repository.py:105-207` |
| **验证人** | Cody |
| **验证结论** | ⚠️ 部分成立 — 方向正确，但上一轮描述的事务缺失不准确 |
| **实际代码** | `conn.commit()` 在 for 循环之后调用，整个 SELECT→INSERT/UPDATE 在隐式事务中。风险窗口在 SELECT 和 INSERT 之间的 TOCTOU：两个并发进程同时 SELECT 到不存在的行，各自 INSERT，第二个因 UNIQUE 约束失败 |
| **严重度** | 🟠 高（非 🔴 严重），因为 WAL 模式 + 30s timeout 降低了触发概率 |
| **建议** | 改用 `INSERT ... ON CONFLICT DO UPDATE` 或添加 `conn.execute("BEGIN IMMEDIATE")` |

### V3: \_base_repositories.py 手动 UPSERT — ⚠️ 部分成立

| 维度 | 详情 |
| --- | --- |
| **文件** | `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py` |
| **行号** | 449-528 |
| **验证人** | Cody |
| **验证结论** | ⚠️ 部分成立 — 但上一轮描述为"手动拼接 SQL"不准确 |
| **实际代码** | 使用 SQLAlchemy ORM（`session.query(...).first()`），不是手动 SQL。有 Session 事务保护。原始 SQL 混合使用也通过 `:source` 命名参数做了参数化 |
| **严重度** | 🟡 中（非 🟠 高），ORM 层 flush 机制 + DB UNIQUE 约束提供了部分保护 |
| **建议** | 使用 `session.merge()` 替代 SELECT→INSERT/UPDATE 模式 |

### V4: Fire-and-forget 异常吞噬 — ⚠️ 部分成立

| 维度 | 详情 |
| --- | --- |
| **文件** | `router.py:356` / `handlers/__init__.py:45-58, 394` |
| **验证人** | Cody |
| **验证结论** | ⚠️ 部分成立 — `router.py:356` 的裸 create_task 是风险点，但内部协程有完整 try/except |
| **实际代码** | `router.py:356` 未保存 create_task 返回值，也未添加 add_done_callback。但 `_fetch_single_background()` 内部有 try/except/finally 完整异常链 + JobManager 状态更新。`handlers/__init__.py` 中 `_fire_and_forget()` 封装了最佳实践（保存引用 + add_done_callback） |
| **严重度** | 🟠 高（单点脆弱，但异常不会静默丢失） |
| **建议** | `router.py:356` 改用 `handlers/__init__.py` 的 `_fire_and_forget()` 封装 |

### V5: WebSocket 认证覆盖 — ❌ 验证不通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `router.py:652-729` / `auth.py:594-639` |
| **验证人** | Cody |
| **验证结论** | ❌ 不通过 — 上一轮报告严重低估了认证覆盖 |
| **实际代码** | WS 端点有完整的 JWT 认证：`extract_ws_bearer_token()` 提取 token + `validate_websocket_token_or_raise()` 三层验证策略（HS256/ES256/JWKS/Supabase Admin API）。主路由有 `dependencies=[Depends(get_current_user)]`，子路由自动继承。AuthMiddleware 正确跳过 WS 升级请求 |
| **影响** | 无实际安全风险，可从行动清单中移除 |

### V6: JobManager 重启恢复机制不完整 — ✅ 验证通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `backend/src/apps/crawler/cattle_global/application/job_manager.py` |
| **行号** | 64, 87-97, 119-151 |
| **验证人** | Archi |
| **验证结论** | ✅ 验证通过 — 上一轮结论准确 |
| **实际代码** | `_load_jobs()` 从 SQLite 恢复 job，但 `background_task` 字段恢复时为 None。asyncio.Task 不可序列化，重启后"running"状态的 job 成为僵尸（没有关联的后台任务） |
| **严重度** | 🔴 严重 |
| **建议** | 启动时将所有 "running" job 标记为 "interrupted" |

### V7: SQLite DB 备份策略 — ❌ 验证不通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `scripts/backup_sqlite.py` / `backend/core/scheduler_engine.py:228-259` |
| **验证人** | Archi |
| **验证结论** | ❌ 不通过 — 上一轮报告声称"无备份脚本"是错误的 |
| **实际代码** | 存在两份备份方案：(1) `scripts/backup_sqlite.py` 完整的 SQLite .backup API 备份脚本，支持增量备份、7天保留、自动过期；(2) `scheduler_engine.py` 内置 gzip 压缩备份。DB_PATHS 中实际物理 DB 为 20 个（非 23 个），因多个 source_name 共享同一 DB 文件 |
| **影响** | 备份基础设施已存在，上一轮结论需撤销。但需确认备份脚本是否在 cron/调度中实际运行 |

### V8: 适配器无统一抽象 — ❌ 验证不通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `base_collector.py:41-635` / `entities.py:127-156` |
| **验证人** | Archi |
| **验证结论** | ❌ 不通过 — 上一轮报告低估了架构设计 |
| **实际代码** | `BaseCollector(ABC)` 是 43 个采集器的抽象基类，提供统一 `collect()` 入口、`_fetch_external()` 钩子、增量 checkpoint、数据清洗框架。`FetchResult` dataclass 是统一返回值结构。22 个 `fetch_*` 函数是老脚本兼容层 |
| **影响** | 架构设计比报告中描述的完善。双轨模式（BaseCollector + 老脚本）是历史遗留，非设计缺陷 |

### V9: Feature Flag 是编译时而非运行时 — ✅ 验证通过

| 维度 | 详情 |
| --- | --- |
| **文件** | `src/api/system/cattle-global-ddd.ts:149-151` / `.env.local:91` |
| **验证人** | Archi |
| **验证结论** | ✅ 验证通过 — 上一轮结论准确 |
| **实际代码** | `isCGDDDMode()` 直接读取 `import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE`，Vite 编译时静态替换。后端无动态 Feature Flag API。切换需修改 .env.local 并重新构建 |
| **严重度** | 🟠 高（回滚需 5-10 分钟重新部署） |

### V10: SCRIPT_KEY_TO_SOURCE 映射表 — ⚠️ 部分成立

| 维度 | 详情 |
| --- | --- |
| **文件** | `src/api/system/cattle-global-scripts.ts:33-96` |
| **验证人** | Archi |
| **验证结论** | ⚠️ 部分成立 — 数量差 1（实际 63），其余准确 |
| **实际代码** | 63 个条目（上一轮说 62）。4 个非整数 order 值（8.6/8.7/13.5/53.5）。usda_psd 不在映射表中，走独立 `triggerUsdaPsdPull()` 路径 |
| **影响** | 方向正确，计数有 1 个偏差。核心风险（非整数 order 暗示的手动维护脆弱性）依然存在 |

---

## 📊 验证汇总

| # | 验证项 | 结论 | 上一轮严重度 | 修正后严重度 | 上一轮准确性 |
| --- | --- | --- | :-: | :-: | :-: |
| V1 | SQL 注入风险 | ❌ 不通过 | 🔴严重 | 🟢无风险 | 误判 |
| V2 | upsert_raw 竞态条件 | ⚠️ 部分成立 | 🔴严重 | 🟠高 | 方向正确，高估 |
| V3 | \_base_repositories 手动 UPSERT | ⚠️ 部分成立 | 🟡中 | 🟡中 | 基本正确 |
| V4 | Fire-and-forget 异常吞噬 | ⚠️ 部分成立 | 🟠高 | 🟠高 | 方向正确，高估 |
| V5 | WebSocket 认证 | ❌ 不通过 | 🔴严重 | 🟢无风险 | 误判 |
| V6 | JobManager 僵尸 job | ✅ 通过 | 🔴严重 | 🔴严重 | 准确 |
| V7 | DB 无备份 | ❌ 不通过 | 🔴严重 | 🟢已覆盖 | 误判 |
| V8 | Adapter 无统一抽象 | ❌ 不通过 | 🟡中 | 🟢已覆盖 | 误判 |
| V9 | Feature Flag 编译时 | ✅ 通过 | 🟠高 | 🟠高 | 准确 |
| V10 | SCRIPT_KEY_TO_SOURCE 62 条目 | ⚠️ 部分成立 | 🟡中 | 🟡中 | 基本正确 |

---

## ✅ 行动清单（修正后，按实际优先级）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | V6: JobManager 启动时标记 "running" job 为 "interrupted"，清理僵尸 | 后端开发 | P0 | 本周 |
| 2 | V2: upsert_raw() 改用 `INSERT ... ON CONFLICT DO UPDATE` 替代 SELECT→INSERT/UPDATE | 后端开发 | P0 | 本周 |
| 3 | V4: router.py:356 改用 `_fire_and_forget()` 封装，添加 add_done_callback | 后端开发 | P1 | 下周 |
| 4 | V3: \_base_repositories.py 用 `session.merge()` 替代 SELECT→INSERT/UPDATE | 后端开发 | P1 | 下周 |
| 5 | V9: Feature Flag 改为运行时配置（后端 API 动态获取） | 前端开发 | P1 | 本月 |
| 6 | V7: 确认 `scripts/backup_sqlite.py` 是否在 cron/调度中实际运行，如否则接入 | SRE | P2 | 本月 |

---

## ⚠️ 待完善 / 已知局限

- 仅验证了上一轮报告的 10 项结论，未覆盖测试缺口（Tessa 报告）和可运维性（Rex 报告）的全部结论
- Rex 报告的 SRE-001 到 SRE-022 共 22 项未逐行验证，其中可能存在类似误判
- Tessa 报告的测试覆盖统计基于实际文件读取，相对可靠，无需重新验证
- 备份脚本存在但需确认是否实际运行

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）V1-V5 验证产出：源码逐行验证，附文件路径和行号
- Archi（架构师）V6-V10 验证产出：源码逐行验证，附文件路径和行号
- 上一轮综合报告：`deliverables/engineering-assurance/e2e-audit-review-2026-08-01.md`
- 原始审计报告：`cattle-global-e2e-fullchain-report_20260801.md`

---

> 本报告由工程保障团队 AI 协作生成，基于源代码逐行验证。关键决策请由人类工程负责人复核。
