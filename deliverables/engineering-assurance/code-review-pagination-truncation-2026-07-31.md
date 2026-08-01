# Global Cattle 分页截断 — 综合修复报告

**日期**：2026-07-31 **工作流**：工作流 1 — 全面代码审查 + 架构评估 + 测试规划 **参与成员**：Cody（代码审查师）、Archi（架构师）、Tessa（测试专家）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：**Request Changes** — 7 张表（共 213+ 表）因后端排序检测不完整 + 前端分页逻辑缺陷导致数据截断，需 4 项修复后合并
- 严重度分布：🔴严重 4 项 / 🟠高 4 项 / 🟡中 3 项 / 🟢低 2 项
- 阻塞 / 非阻塞：**阻塞** — P0 修复（后端排序 + 前端 null filter）必须合并前完成
- 修复改动量小（~30 行 Python + ~30 行 TypeScript），风险低，影响表数 100+

---

## 🎯 核心结论卡片

| 项目       | 内容                                               |
| ---------- | -------------------------------------------------- |
| 整体评级   | 🔴 不通过（需修复后重新审查）                      |
| 阻塞项数量 | 4（P0 修复项）                                     |
| 关键行动项 | 4 条                                               |
| 建议下一步 | 按 P0→P1 顺序修复，修复后运行 Tessa 的三层测试套件 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性 | `_base_repositories.py:750-751` | 排序列硬编码 `end_date`，多数表无 ORDER BY，SQLite 按 rowid（插入顺序）返回 → 截断丢失最新数据 | 扩展为候选链：`end_date` → `date` → `calendar_date` → `time` → `year` | Cody |
| 2 | 🔴严重 | 逻辑 | `fetcher.ts:592` | `column: null` 时构造 `opts = {}`（truthy），触发 `effectiveMaxPages=1`，`us_pdsi_state`（23,670行）只拿 10,000 行 | 改为 `filter.column ? { ... } : undefined` | Cody |
| 3 | 🔴严重 | 逻辑 | `fetcher.ts:433-437` | `effectiveMaxPages` 的 `filter` 判断为对象引用（非 `filter.column`），`filter={}` 触发单页限制 | 判断改为 `filter?.column` | Cody |
| 4 | 🔴严重 | 安全性 | `_base_repositories.py:750-751` | `end_date` 硬编码未经过 `_safe_column_name` 验证，破坏安全模式一致性 | 排序列也通过白名单验证 | Cody |
| 5 | 🟠高 | 正确性 | `_base_repositories.py:697-738` | `date_range` 无匹配列时**静默忽略**，调用方无感知 | 记录 warning 日志 | Cody |
| 6 | 🟠高 | 鲁棒性 | `_base_repositories.py:745` | `page` 参数无上限校验 | 添加 `page > 100` 拒绝 | Cody |
| 7 | 🟠高 | 鲁棒性 | `fetcher.ts:445` | 分页终止条件 `allRows.length > 0`：某页异常返回 0 行时提前退出，truncated=true 误导 | 区分"空表"和"异常空页" | Cody |
| 8 | 🟠高 | 正确性 | `fetcher.ts:592` | `fetchCrossSourceData` 中无 filter 跨国源（如 climate）走 `pageSize=500×4=2000`，对 `us_pdsi_state`（23,670行）不够 | 无 filter 跨国源也传 `pageSizeOverride=10000` | Archi |
| 9 | 🟡中 | 性能 | `_base_repositories.py:753` | ORDER BY 列无索引，大表全表扫描 + 排序 | 为大表日期列添加索引 | Cody |
| 10 | 🟡中 | 性能 | `_base_repositories.py:753` | OFFSET 大偏移量下 SQLite 需扫描丢弃前 N 行 | 考虑 keyset 分页（后续优化） | Cody |
| 11 | 🟡中 | 语义 | `sample_data_handler.py:67` | 采样固定取第 1 页，依赖 `query_table` 排序 → 修复底层后继承修复 | 无需改动（决策 2 选项 A） | Cody |
| 12 | 🟢低 | 可读性 | `_base_repositories.py:747-751` | 注释过长（4 行），可精简 | 简化注释 | Cody |
| 13 | 🟢低 | 可读性 | `fetcher.ts:425` | `defaultPageSize` 依赖 `filter` 对象引用（非布尔），语义模糊 | 改为 `filter?.column ? 10000 : 500` | Cody |

---

## 🏗️ 架构影响评估（Archi）

### 修复方案总览

| 优先级 | 修复项                                | 改动量            | 影响表数        | 风险 |
| ------ | ------------------------------------- | ----------------- | --------------- | ---- |
| **P0** | 后端 `query_table` 日期列扩展         | ~10 行 Python     | 全局 100+ 表    | 低   |
| **P0** | 前端 null filter 修复                 | 1 行 TypeScript   | 1 表            | 极低 |
| **P1** | 跨国源动态分页（`effectiveMaxPages`） | ~20 行 TypeScript | 38 跨国源       | 低   |
| **P1** | 无 filter 跨国源 pageSize 提升        | ~5 行 TypeScript  | 1 表（climate） | 极低 |

### ADR 决策摘要

1. **日期列扩展**：选优先级链 `end_date → date → calendar_date → time → year`（静态候选列表，改动最小）
2. **采样接口**：统一修复底层 `query_table`，`SampleDataHandler` 零改动继承（语义自然对齐）
3. **跨国源分页**：选动态计算 `ceil(total / pageSize)`，辅以 MAX_PAGE 硬上限
4. **null filter**：`column: null → opts = undefined`，语义修正（bug fix，非设计权衡）

### 兼容性矩阵

| 表分类 | 数量 | 当前排序 | 修复后排序 | 风险 |
| --- | --- | --- | --- | --- |
| 有 `end_date` | ~15 | ORDER BY end_date DESC | 不变 | **零风险** |
| 有 `date`（无 end_date） | ~50+ | 无排序 | ORDER BY date DESC | **低风险** |
| 有 `calendar_date` | ~7 | 无排序 | ORDER BY calendar_date DESC | **低风险** |
| 有 `year`（无以上） | ~30 | 无排序 | ORDER BY year DESC | **低风险** |
| 有 `time` | ~5 | 无排序 | ORDER BY time DESC | **极低风险** |
| 无任何日期列 | ~100 | 无排序 | 无排序（不变） | **零风险** |

### 特别关注的大表

- **`mla_report6_indicators_by_saleyard`**（8,266,409 行）：`calendar_date` 无索引时全表扫描，需验证索引
- **`nass_cattle_data`**（423,560 行）：修复后采样从"随机"变为"最新"，这是**期望的行为改变**
- **`euro_meat_prod`**（515,337 行）：同上

---

## 🧪 测试覆盖评估（Tessa）

### 现有覆盖缺口（关键发现）

| 模块                               | 当前覆盖 | 缺口                                   |
| ---------------------------------- | -------- | -------------------------------------- |
| `query_table` ORDER BY 逻辑        | **0%**   | 所有日期列变体未测试                   |
| `fetchAllPages` effectiveMaxPages  | ~60%     | `pageSizeOverride >= 50000` 分支未覆盖 |
| `fetchCrossSourceData` column:null | **0%**   | 仅此路径触发 PDSI 截断                 |
| `sample_data_handler.py`           | **0%**   | 采样修复回归保护为零                   |

### 测试策略（三层金字塔）

```
        ┌──────────────────┐
        │   E2E / 回归      │  1-2 个用例（7 表验证 + 200+ 表冒烟）
        │  (手工 + 脚本)    │
        ├──────────────────┤
        │   集成测试         │  10-15 个用例（真实 DB 文件 + in-memory SQLite）
        │  (pytest + vitest)│
        ├──────────────────┤
        │   单元测试         │  30-40 个用例（纯逻辑 + mock 隔离）
        │  (pytest + vitest)│
        └──────────────────┘
```

### 关键测试用例（P0 优先）

**后端**：

- UT-QT-01~10：日期列候选链（end_date/date/period/periodo/ref_date）排序验证
- IT-QT-01：7 个截断表修复后最新数据在前
- IT-QT-03：分页一致性（分页拼接 = 全量查询）

**前端**：

- UT-FAP-02/03：`pageSizeOverride >= 50000` → `effectiveMaxPages = 8`
- UT-FCS-01/03：`column: null` → `opts = undefined`
- IT-FAP-03：`fetchCrossSourceData('usa')` climate 表全量拉取

### 覆盖率目标

| 模块                               | 当前 | 目标  |
| ---------------------------------- | ---- | ----- |
| `query_table` ORDER BY             | 0%   | ≥ 90% |
| `fetchAllPages` effectiveMaxPages  | ~60% | ≥ 95% |
| `fetchCrossSourceData` column:null | 0%   | 100%  |
| `sample_data_handler`              | 0%   | ≥ 80% |
| `fetcher.ts` 整体                  | ~70% | ≥ 90% |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **后端** `_base_repositories.py:750-751`：扩展排序列为候选链 `end_date → date → calendar_date → time → year`，并过 `_safe_column_name` 验证 | 开发者 | P0 | 本迭代 |
| 2 | **前端** `fetcher.ts:592`：将 `filter.column ? { ... } : {}` 改为 `filter.column ? { ... } : undefined` | 开发者 | P0 | 本迭代 |
| 3 | **前端** `fetcher.ts:433`：`effectiveMaxPages` 的 filter 判断改为 `filter?.column`，并改为动态计算 `ceil(total/pageSize)` | 开发者 | P1 | 本迭代 |
| 4 | **前端** `fetcher.ts:590`：无 filter 跨国源也传 `pageSizeOverride=10000`（解决 climate 表 23,670 行 > 2,000 的问题） | 开发者 | P1 | 本迭代 |
| 5 | **测试** 编写 `test_query_table.py`（10 个用例）+ 扩展 `fetcher.test.ts`（11 个用例） | Tessa / 开发者 | P1 | 修复后立即 |
| 6 | **测试** 编写 `qa_pagination_fix.py` 验证脚本（7 表 + 30 表冒烟） | Tessa / 开发者 | P2 | 下迭代 |
| 7 | **后端** `_base_repositories.py:697`：date_range 无匹配列时记录 warning 日志 | 开发者 | P2 | 下迭代 |
| 8 | **后端** `_base_repositories.py:745`：page 参数添加上限校验（> 100 拒绝） | 开发者 | P2 | 下迭代 |
| 9 | **运维** 验证大表（mla_report6/euro_meat_prod/nass_cattle_data）的日期列索引 | SRE / 开发者 | P2 | 下迭代 |

---

## ⚠️ 待完善 / 已知局限

- `year` 列排序仅保证年级降序，同年内无序。对于需要同年内稳定的场景（如 `fao_prices` 同年多 item），可后续加复合排序 `ORDER BY year DESC, item DESC`
- 列名大小写：当前 `in columns` 精确匹配。若某表列名是 `End_Date` 而非 `end_date`，会被跳过。建议做 case-insensitive 匹配
- `time` 列语义审计：需确认所有含 `time` 列的表确实将其作为日期列使用（非时间戳/时长等）
- `mla_report6_indicators_by_saleyard`（830 万行）的 `calendar_date` 索引状态未验证
- 动态分页的鸡生蛋问题（total 在第一页返回后才知道）已由 Archi 给出可行方案，需在实际实现中验证

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：`_base_repositories.py` / `fetcher.ts` / `sample_data_handler.py` 三维度审查，发现 13 个问题（4 严重 / 4 高 / 3 中 / 2 低）
- Archi（架构师）原始产出：ADR-001 含 5 项架构决策、兼容性矩阵、大表性能评估
- Tessa（测试专家）原始产出：三层测试计划（55+ 用例）、覆盖率目标、分阶段实施建议
- 基础排查数据：`cattle-global-pagination-truncation_20260731.md`（7 表截断、19 个 DB 逐表检查）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
