# 事故复盘：Cattle-Global 澳大利亚 Tab 数据停滞于 2025-12

**事故编号**：INC-2026-CG-AU-001 **日期**：2026-08-02 **工作流**：工作流 3（事故响应） **参与成员**：Cody（代码审查师）· Archi（架构师）· Rex（SRE 工程师） **关联服务**：cattle-global / data-analysis

---

## 📌 TL;DR（执行摘要）

- 澳大利亚 Tab 全部图表（牛肉指数、存栏分类、屠宰产量、各省分布等 7 张）数据停于 2025-12，根因为 4 个 bug（MLA 爬虫 3 项 + 后端 `period` 字符串比较 1 项）+ 1 项架构治本改造
- 核心故障：`period` 列跨表混用格式（ABS=`YYYY-QN` / MLA=`YYYY-MM-DD`），后端 `query_table` 做原始字符串比较，`'2026-Q1'` 的第 6 字符 `'Q'(81) > '2026-08-31'` 的第 6 字符 `'0'(48)`，336 行 2026 数据被静默剔除
- 严重度分布：🔴 严重 1 项（后端日期过滤）/ 🟠 高 3 项（MLA 爬虫 3 bug）
- 全部修复已落地并验证通过；治本方案（`period_norm` 列）已实施，CASE/GLOB hack 已删除

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                         |
| ---------- | ---------------------------------------------------------------------------- |
| 整体评级   | 🟢 通过（全部修复已验证，无残余阻塞）                                        |
| 阻塞项数量 | 0                                                                            |
| 关键行动项 | 8 条已完成 + 5 条预防建议                                                    |
| 建议下一步 | 部署代码变更、启用数据新鲜度监控、关注 `aus_export_price_idx` 孤儿表写入归属 |

---

## 1. 事故时间线

| 阶段 | 事件 | 状态 |
| --- | --- | --- |
| **发现** | 用户观察到澳大利亚 Tab 全部图表数据停在 2025-12 | — |
| **排查-1** | 排除分页假象：`pageSize=50000` 全拉，非截断 | ✅ |
| **排查-2** | 确认 DB 中 3 张 ABS 表有 2026-Q1 数据（336 行），排除爬虫未入库 | ✅ |
| **排查-3** | 通过 API URL 模拟查询，定位根因：`'2026-Q1' > '2026-08-31'`（字符串比较），季度数据被静默剔除 | ✅ |
| **修复-A** | `australia_mla.py` 修复 3 个爬虫 bug（表名错误 / completed 死循环 / fetch_state 覆盖） | ✅ |
| **修复-B1** | `_base_repositories.py` 添加 CASE/GLOB 临时补丁（查询时转换 `YYYY-QN` → `YYYY-MM`） | ✅ |
| **架构改造** | 3 张 ABS 表新增 `period_norm` 列（利用已有 `freq='Quarterly'`），适配器自动计算季度末月 | ✅ |
| **修复-B2** | `_base_repositories.py` 候选链 `period_norm` 优先于 `period`，**删除** CASE/GLOB hack | ✅ |
| **验证-1** | 全量 12 张 `period` 列表扫描，仅 AUS ABS 3 张为 YYYY-QN 格式，其余 9 张安全 | ✅ |
| **验证-2** | 336 行 2026-Q1 全部恢复；旧逻辑 `COUNT=4152` vs 新逻辑 `=4325`；`latest=2026-03` | ✅ |

---

## 2. 影响范围

### 用户可见影响

- 澳大利亚 Tab **全部**依赖`period`过滤的图表显示到 2025-12 为止，2026 年数据完全不可见
- 受影响图表：牛肉指数、存栏分类、屠宰产量、各省分布、屠宰量/产量双线对比等 7 张
- API 始终返回 HTTP 200（静默丢失特性——无报错、无告警）

### 数据层面影响

| 表                     | 格式    | 丢失行数 | 所在 DB             |
| ---------------------- | ------- | -------- | ------------------- |
| `aus_slaughter_v2`     | YYYY-QN | 173      | cattle_australia.db |
| `aus_meat_prod_v2`     | YYYY-QN | 150      | cattle_australia.db |
| `aus_export_price_idx` | YYYY-QN | 13       | cattle_australia.db |
| **合计**               | —       | **336**  |                     |

- DB 侧数据完整（无损坏、无丢失），仅查询层过滤逻辑错误
- MLA 日/月度表（YYYY-MM-DD 格式）不受影响
- EUR/8 张 MIXED 表含年度码无季度行，不受影响

---

## 3. SEV 评级

**SEV-3（数据正确性降级）**

| 维度       | 判定                                           |
| ---------- | ---------------------------------------------- |
| 服务可用性 | 无中断，API 正常返回 200                       |
| 数据正确性 | 部分数据静默缺失但无损坏——DB 内数据完整        |
| 用户影响   | 单一区域（澳大利亚）分析功能降级，其余区域正常 |
| 可恢复性   | 数据完整入库，修复后即时恢复，无需回补         |
| 持续时间   | 用户反馈驱动发现（非实时）                     |

> **SRE 注**：静默丢失比显式报错更危险——绕过所有告警。若发生在低频更新表上，可能数月后才暴露。此次侥幸在 3 个月内被发现。

---

## 4. 根因分析（5 Why）

### 4.1 核心故障：后端日期字符串比较

**直接原因**：`_base_repositories.py:query_table` 对 `period`（TEXT）做原始字符串比较：

```sql
WHERE "period" >= '2020-01-01' AND "period" <= '2026-08-31'
```

`'2026-Q1'` 第 6 字符 `'Q'(81) > '2026-08-31'` 第 6 字符 `'0'(48)` → 全部 2026 季度行被 `<=` 静默排除。

| 层 | 问题 | 答案 |
| --- | --- | --- |
| **Why 1** | 为什么 2026 数据不可见？ | SQL 字符串比较 `'2026-Q1' > '2026-08-31'` 为真，WHERE 过滤了所有季度行 |
| **Why 2** | 为什么字符串比较失败？ | `period` 列同时存两种不可比格式：ABS=`YYYY-QN` vs MLA=`YYYY-MM-DD`，逐字符 ASCII 比较 |
| **Why 3** | 为什么同一列允许混用格式？ | 各适配器独立写入，无格式校验、无规范化步骤 |
| **Why 4** | 为什么查询层未发现？ | `query_table` 假设 `period` 统一可比较，未利用已存在的 `freq` 列做格式判别 |
| **Why 5（根因）** | 为什么架构允许这种脆弱性？ | **跨数据源的 temporal dimension 缺乏统一规范化层**。`freq` 列已存在（说明格式信息已知），但从未被查询层或校验层使用——信息存在但未消费 |

### 4.2 MLA 爬虫 3 个 bug

| Bug | 直接原因 | 根因 |
| --- | --- | --- |
| 表名错误 | 读 `indicators`（空表）而非 `mla_indicators`（19 行） | 命名歧义 + 无外键约束 |
| completed 死循环 | `total_inserted==0` 时 `completed` 永远为 0 | 边界条件遗漏（INSERT OR IGNORE 全跳过场景） |
| fetch_state 覆盖 | 多参数逐条写入，末条覆盖前条 | 多状态写入未聚合 |

---

## 5. 修复清单

### 5.1 已完成（8 项）

| # | 严重度 | 类别 | 文件:行 | 问题 | 修复方式 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴 | 后端 | `_base_repositories.py:715-740` | `period` TEXT 字符串比较，`'Q'>'0'` 导致季度数据被丢弃 | 新增 `period_norm` 列优先比较（治本），删除 CASE/GLOB hack | Archi + 主理人 |
| 2 | 🟠 | 爬虫 | `australia_mla.py:~421` | `_get_indicator_ids` 读 `indicators`（0 行） | 改为读 `mla_indicators` + fallback | Cody |
| 3 | 🟠 | 爬虫 | `australia_mla.py:~574` | `completed` 判定 `errors==0 AND total_inserted>0` → 死循环 | 改为 `errors==0` | Cody |
| 4 | 🟠 | 爬虫 | `australia_mla.py:~181-210` | 多参数 report fetch_state 互相覆盖 | 聚合写入一条 | Cody |
| 5 | 🟡 | 适配器 | `australia_abs.py:141-152` | 新写入行无 `period_norm` | 自动计算（`freq='Quarterly'` → `q*3`=季末月） | Archi + 主理人 |
| 6 | 🟡 | DB | 3 张 ABS 表 | 历史行无 `period_norm` | DDL + 67,553 行回填 | 迁移脚本 |
| 7 | 🟡 | 基础设施 | `backend/scripts/migrate_period_norm.py` | 无可重复迁移机制 | 新建幂等脚本 | 主理人 |
| 8 | 🟢 | 验证 | 全仓 12 张表 + 336 行 | — | 旧 vs 新 SQL 对照验证 | 主理人 |

### 5.2 建议预防项（5 条）

| # | 优先级 | 行动 | 说明 |
| --- | --- | --- | --- |
| P1 | **高** | **数据新鲜度监控** | 按源+表维度监控 `MAX(period_norm)` 滞后，超过预期周期触发告警 |
| P2 | **高** | **写入格式校验** | 基类中基于 `freq` 列强制校验 `period` 格式，不符拒绝写入+告警 |
| P3 | **高** | **查询层回归测试** | `query_table` 参数化测试覆盖三种日期格式的正确性 |
| P4 | 中 | **规范化列推广** | 逐步为所有含 `period` 的表新增 `period_norm`，统一查询走规范化列 |
| P5 | 中 | **静默失败检测** | API 层断言：`MAX(period)` in response ≠ `MAX(period_norm)` in DB → WARN |

---

## 6. 预防措施：三层防护体系

```
写入层（格式校验 + 规范化）
  freq='Quarterly' → period 必须 YYYY-QN, period_norm 自动算
  freq='Monthly'   → period 必须 YYYY-MM,  period_norm 等价
  违规 → 拒绝写入 + 告警
       ↓
查询层（仅比较规范化列）
  WHERE period_norm >= '2020-01' AND period_norm <= '2026-08'
  candidate = ['period_norm', 'year', 'month']（period 原始值不参与范围比较）
       ↓
监控层（新鲜度 + 一致性）
  Alert: MAX(period_norm) 滞后 > 预期周期
  Alert: API MAX(period) ≠ DB MAX(period_norm)
```

---

## 7. 架构改造详情

### 决策 ADR（Archi 产出，已执行）

采用**预处理规范化列**策略淘汰临时 CASE/GLOB hack：

| 方案                          | 结论                                      |
| ----------------------------- | ----------------------------------------- |
| A. `period_norm` 列（本方案） | ✅ 采用：一次计算、可索引、SQL 简洁、通用 |
| B. 保持 CASE/GLOB hack        | ❌ SQL 复杂、每次计算、不可索引、技术债   |
| C. period 列存规范化值        | ❌ 破坏性太大（影响前端所有引用）         |
| D. 应用层过滤                 | ❌ O(n) 全量加载、分页失效                |

### 修改文件

| 文件                            | 改动                                                       |
| ------------------------------- | ---------------------------------------------------------- |
| `_base_repositories.py:717`     | 候选链加 `"period_norm"`（优先于 `"period"`）              |
| `_base_repositories.py:723-733` | **删除** 10 行 CASE/GLOB hack                              |
| `australia_abs.py:141-152`      | **新增** `period_norm` 自动计算（Q1→03/Q2→06/Q3→09/Q4→12） |
| `migrate_period_norm.py`        | **新建** DDL + 回填脚本（已执行，67,553 行）               |

### 换算规则

`2026-Q1 → 2026-03` / `Q2 → 06` / `Q3 → 09` / `Q4 → 12`（季度末月）。未来新季度源仅需在适配器中加 8 行换算，查询层自动兼容。

### 验证结果

```
旧逻辑（bug）          新逻辑（period_norm）
aus_slaughter_v2   4,152 行     4,325 行 (+173 ✅)
aus_meat_prod_v2   3,600 行     3,750 行 (+150 ✅)
aus_export_price_idx 291 行       304 行 (+13 ✅)
latest=2026-03，336 行 100% 恢复
```

---

## ⚠️ 已知局限 / 待完善

- `aus_export_price_idx` 表被登记在 Collector 的 `_TABLES` 中，但当前代码无适配器写入（v1 遗留数据），建议单独核实维护归属
- `period_norm` 换算公式假设 `freq='Quarterly'` 等同于 `period='YYYY-QN'`，若未来其他源用 'Quarterly' 但周期不同（如 '2026-S1' 半年），需扩展公式
- 迁移脚本当前幂等性依赖于 `WHERE period_norm IS NULL`，若中途新增行且 `period_norm` 已由适配器填充，不会重复回填（预期行为）
- 前端 extractors / API 端点未受影响（`period` 列保持原样展示），但需在部署后验证澳大利亚 tab 图表正常显示到 2026-03

---

## 📚 数据来源 & 成员产出索引

- **Archi（架构师）**：ADR-001 `period_norm` 方案 + 精确实现规格（含 `_base_repositories.py` / `australia_abs.py` / 迁移脚本的逐行改动）
- **Rex（SRE 工程师）**：事故复盘文档（时间线 / 影响范围 / SEV-3 评级 / 5 Why 根因 / 预防措施 / 三层防护体系）
- **Cody（代码审查师）**：MLA 爬虫 3 个 bug 的识别与修复建议（`australia_mla.py`）
- **主理人汇编**：全量 12 张 `period` 列表扫描 / `freq='Quarterly'` 格式发现 / 迁移脚本编写与执行 / 最终验证

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
