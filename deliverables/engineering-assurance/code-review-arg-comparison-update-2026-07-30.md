# Argentina 跨国对比价格表增量续更 — 综合代码审查报告

**日期**: 2026-07-30 **工作流**: 工作流 1（全面代码审查） **参与成员**: Cody（代码审查师）/ Archi（架构师）/ Tessa（测试专家） **审查对象**: commit `8e1965fc` on `feat/rebuild-arg-prices-alt-src`，3 个文件

---

## 📌 TL;DR（执行摘要）

- **整体结论**: 增量续更机制的核心设计（增量策略、数据源拆分、row_hash 去重、非致命调度）正确且可运行，数据已从 2025-12 成功续更至 2026-07。但存在 2 项严重问题（路径注入 + SQL 表名拼接）需在合并前修复，另有 3 项高优问题建议同一 sprint 内处理。
- **严重度分布**: 🔴严重 2 项 / 🟠高 3 项 / 🟡中 5 项 / 🟢低 3 项
- **阻塞 / 非阻塞**: 2 项 🔴 阻塞合并；其余非阻塞但建议尽快处理
- **测试债务**: 该功能零测试覆盖，已规划 15 个测试用例待实现

---

## 🎯 核心结论卡片

| 项目       | 内容                                        |
| ---------- | ------------------------------------------- |
| 整体评级   | 🟡 有条件通过（修复 2 项 🔴 后合并）        |
| 阻塞项数量 | 2                                           |
| 关键行动项 | 8 条                                        |
| 建议下一步 | 修复 #1 #2 后合并；#3 #4 #5 列入下个 sprint |

---

## 🔍 审查发现（按严重度排序，去重合并）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 安全 | argentina_magyp.py:375 | `Path(__file__).resolve().parents[7]` 硬编码路径层级，打包/重构/容器化后失效 | 改用环境变量 `SCRIPTS_DIR` 或由 collector 传入 `scripts_path` | Cody |
| 2 | 🔴严重 | 安全 | update_arg_comparison.py:134,449,688 | `get_max_period()` / `insert_rows()` / `main()` 中表名通过 f-string 拼接入 SQL，函数签名接受任意 str | 添加 `_ALLOWED_TABLES` 白名单校验 | Cody |
| 3 | 🟠高 | 并发 | update_arg_comparison.py:486 | `sqlite3.connect()` 裸连接无 WAL/busy_timeout，未来并行化时 `SQLITE_BUSY` 无重试 | 改用 `connection_factory.connect()` 或显式设 `timeout=30` + `PRAGMA journal_mode=WAL` | Cody+Archi |
| 4 | 🟠高 | 正确性 | update_arg_comparison.py:462-577 | `run_update()` 假设目标表已有 `row_hash`/`crawled_at` 列，未做 schema 兼容检查 | 开头调用 `_ensure_comparison_table()` 或检测 + `ALTER TABLE ADD COLUMN` | Cody |
| 5 | 🟠高 | 架构 | argentina_magyp.py:357-391 | `update_comparison_tables()` 是跨 5 源聚合逻辑，放在 MAGyP adapter 层导致职责不清 | 迁移到 collector 层或独立 `comparison_updater.py` service | Archi |
| 6 | 🟡中 | 正确性 | argentina_collector.py:100,110-112 | 续更失败时 DB error 路径计入 `total_errors`，异常路径不计入，行为不一致 | 统一为都不计入（非关键路径） | Cody |
| 7 | 🟡中 | 性能 | update_arg_comparison.py:155,168 | `fetch_argentina()` 同一 Excel 文件被 `pd.read_excel` 读取两次 | 第二次改用 `raw.iloc[header_row:]` 重用首次读取结果 | Cody |
| 8 | 🟡中 | 一致性 | update_arg_comparison.py:487,594 vs argentina_magyp.py:219 | 同一 DB 不同调用方设置不同 `foreign_keys` PRAGMA（OFF vs ON） | 统一为 ON 或通过 `connection_factory` 集中管理 | Cody |
| 9 | 🟡中 | 性能 | argentina_collector.py:95-113 | `fetch_argentina_magyp()` 与 `update_comparison_tables()` 串行 await，无数据依赖可并行 | 解决 #3 后改用 `asyncio.gather()` 节省 3-5 秒 | Archi |
| 10 | 🟡中 | 健壮性 | update_arg_comparison.py（增量策略） | 数据源临时不可达时产生永久缺口（max_period 已越过该月）；无法回填历史修正 | 增加 `missing_periods` 元数据表 + `--backfill-from` 参数 | Archi |
| 11 | 🟢低 | 安全 | update_arg_comparison.py:144 | `compute_row_hash()` 使用 MD5（非加密用途可接受） | 可选迁移至 SHA-256 | Cody |
| 12 | 🟢低 | 性能 | update_arg_comparison.py:186 | `df.iterrows()` 逐行遍历，当前数据量小无实际影响 | 可改用向量化操作 | Cody |
| 13 | 🟢低 | 可运维性 | argentina_collector.py:110-112 | 续更失败无告警/无重试/无指标暴露，运维无法感知对比表落后 | `FetchResult` 增加 `comparison_status` 字段 + 独立重试 | Archi |

---

## 🏗️ 架构影响评估

**Archi 结论**: 核心设计正确，主要问题在 DB 连接规范化和架构层级划分。

1. **同步/异步混合模式**: 合理。`run_update()` 使用 `requests`（同步）+ `sqlite3`（同步），通过 `run_in_executor` 放入线程池是正确做法。改为全异步需重构 5 个独立源的 HTTP 客户端，收益率低。
2. **DB 连接隔离**: 当前串行执行无竞态，但裸连接缺少 WAL 保护，未来并行化风险高。需统一使用 `connection_factory.connect()`。
3. **架构层级**: `update_comparison_tables()` 放在 adapter 层违反单一职责原则。建议迁移到 collector 层或独立 service。
4. **增量策略**: 核心策略正确（max_period 过滤 + INSERT OR REPLACE + row_hash 幂等）。两个边界场景需关注：源不可达导致永久缺口、历史数据无法回填。
5. **调度可靠性**: "非致命"设计合理（对比表不应阻塞主数据流），但缺少补偿监控机制。

**线程安全结论**: 当前 `_fetch_external()` 串行调用 `fetch_argentina_magyp()` → `update_comparison_tables()`，对 `cattle_argentina.db` 的访问是顺序的，无竞态条件。但多 collector 实例并发运行时有潜在风险。

---

## 🧪 测试覆盖评估

**Tessa 结论**: 该功能零测试覆盖，属于 Medium-Impact 测试债务。

### 现有测试状态

- `scripts/update_arg_comparison.py` → 无测试
- `argentina_magyp.py:update_comparison_tables()` → 无测试
- `argentina_collector.py` comparison 集成 → 无测试

### 测试用例规划（15 项）

| 优先级 | 用例数 | 覆盖范围 |
| --- | --- | --- |
| P0（阻塞级） | 5 | dry-run 不写入 / 增量过滤 / 幂等性 / 零新行快退 / DB 不存在 |
| P1（关键级） | 6 | HTTP 重试 / 部分源失败 / 事务 rollback / import 失败路径 / Collector 集成 |
| P2（可选） | 4 | SQLite 并发 / row_hash 稳定性 / float 精度 / 全源失败 |

### 测试基础设施建议

- **Runner**: pytest + pytest-asyncio
- **Mock 策略**: SQLite `:memory:` 预填充 + `unittest.mock.patch` 对 `fetch_*` 函数
- **测试文件**: `test_update_arg_comparison.py` / `test_argentina_magyp_comparison.py` / `test_argentina_collector_comparison.py`
- **建议工期**: P0+P1 覆盖需 2-3 天

---

## ✅ 正面发现

1. **异常安全**: `run_update()` 和 `main()` 均使用 `BEGIN` / `COMMIT` / `ROLLBACK` 正确管理事务
2. **资源管理**: `conn.close()` 在 `try/finally` 中保证执行
3. **参数化查询**: `insert_rows()` 中 VALUES 全部使用 `?` 占位符
4. **HTTP 重试**: `http_get()` 有 3 次重试 + 2 秒间隔
5. **优雅降级**: 各 fetch 函数失败时返回空 dict，不中断整体流程
6. **增量续更**: `get_max_period()` 只拉取新数据，不触碰历史行
7. **数据验证通过**: DB 已从 132 行（2025-12）续更至 139 行（2026-07），列名逐字匹配前端契约

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `parents[7]` 路径注入 — 改用环境变量或参数注入 | 前端工程师 | P0 | 合并前 |
| 2 | 修复表名 SQL 拼接 — 添加 `_ALLOWED_TABLES` 白名单校验 | 前端工程师 | P0 | 合并前 |
| 3 | 统一 DB 连接 — `run_update()` 改用 `connection_factory.connect()` | 前端工程师 | P1 | 下个 sprint |
| 4 | Schema 兼容检查 — `run_update()` 开头确保目标表列存在 | 前端工程师 | P1 | 下个 sprint |
| 5 | 架构重构 — `update_comparison_tables()` 迁移到 collector 层 | 前端工程师 | P1 | 下个 sprint |
| 6 | 统一 collector 错误计数 — 续更失败都不计入 `total_errors` | 前端工程师 | P2 | 下个 sprint |
| 7 | 实现 P0 级测试用例（5 项）— 建立测试基础设施 | 测试工程师 | P1 | 下个 sprint |
| 8 | 增加监控告警 — `FetchResult` 增加 `comparison_status` 字段 | SRE 工程师 | P2 | 下个 sprint |

---

## ⚠️ 待完善 / 已知局限

- FRED 汇率 API（DEXCAUS / DEXUSAL）当前超时不可达，脚本回退使用近似常数 CAD=0.73 / AUD=0.66，加拿大/澳洲数据汇率精度略低
- 3 列仍 NULL（Brasil-MT/MS、Uruguay、Paraguay），与原始冻结表状态一致，非新增缺口
- 续更脚本尚未接入定时调度（已集成到 `ArgentinaCollector._fetch_external()`，但 collector 本身的调度频率取决于上游 scheduler 配置）
- 本次审查未覆盖前端展示层的联动测试

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）** 原始产出: 10 项发现（🔴2/🟠2/🟡4/🟢2）+ 6 项正面发现 + 线程安全结论
- **Archi（架构师）** 原始产出: 5 项评估（高1/中2/低2），确认核心设计正确
- **Tessa（测试专家）** 原始产出: 15 项测试用例规划（P0×5/P1×6/P2×4）+ 测试基础设施建议 + 风险评估

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
