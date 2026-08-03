# 销售信息四级级联筛选改造 — 代码审查报告

**日期**：2026-08-03
**工作流**：工作流 1（全面代码审查）
**参与成员**：Cody（代码审查师）· 实现工程师（impl-profit-sales-cascade）· 主理人复核（数据级验证）

---

## 📌 TL;DR（执行摘要）

- 整体结论：销售信息模块新增"产品名称"第 4 级维度、默认品类=牛产品、四级级联联动与单价自动取数**已实现并通过审查**。
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 2 项（其中 #2 经数据级验证为"零影响"，#1 为后续性能优化）/ 🟢低 4 项。
- 阻塞 / 非阻塞：**无阻塞项**，整体评级 🟡 有条件通过；中级别项均非合入阻断。
- 主理人数据级复核：INNER JOIN 改造前后四个级联维度去重结果**完全一致**（各维度零丢失），其他无参调用方不受影响。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（#1 后续性能优化 / #2 已验证无影响） |
| 建议下一步 | 可合入；#1 列为后续优化，编辑模式建议浏览器点检一次 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
|---|--------|------|---------|----------|----------|------|
| 1 | 🟡 中 | 性能 | ProfitFormDialog.vue:337-353；market_price_service.py:405-479 | `loadCascadeOptions` 每次上游变化都调 `get_distinct_all`，该接口除前端实际仅用的 4 个级联维度外，还计算并返回 11 个全局维度（data_source/feeding_mode/supply_type/price_type/currency_type/grade + 5 个 macro*），其余结果被丢弃；每次 category/origin/factoryCode 变化约执行 15 条 DISTINCT 查询，联动次数线性增长时扫描成本上升。 | ① 后端将不依赖级联参数的固定维度做同进程 memo 缓存或仅在无 cascade 参数时算一次；② 拆出级联专用轻量端点，前端只请求级联维度；③ 至少把级联查询与固定维度拆分。 | Cody（重点 8） |
| 2 | 🟡 中 | 正确性/兼容性 | market_price_service.py:442,472-476 | 无参历史调用（cascade_active=False）时各维虽不再附加上游过滤（保持"全局去重"语义），但数据源由独立 `products`/`prices` 表改为 `prices JOIN products`（INNER JOIN）。若存在孤儿行可能丢失值，影响其他调用 `/distinct-all` 的页面。 | **主理人已数据级验证：见下方"架构影响评估"**，当前库零孤儿行、INNER JOIN 前后去重结果完全一致，无需改动。 | Cody（重点 5） |
| 3 | 🟢 低 | 安全/一致性 | market_price_service.py:422-477 | 本函数无注入风险（列名硬编码、值参数化），但未像 `query_products`/`query_prices` 那样调用 `validate_where_clause` 做防御性校验，存在一致性缺口。 | 拼接完成后对 WHERE 片段调用一次 `validate_where_clause(w)`（列名均在白名单内，不会报错），与其他查询函数保持一致。 | Cody（重点 4） |
| 4 | 🟢 低 | 文档准确性 | market_price_service.py:412-417,463-470 | 注释称"按除自身以外的上游条件收窄"，实际 `filters_except` 排除"自身列"但包含全部其他列（含下游 product_name），是更优的"分面式（faceted）收窄"，措辞不完全一致，易误导维护者。 | 注释改为"按除自身外的其他已选条件（含下游）做分面收窄"。 | Cody（重点 1/5） |
| 5 | 🟢 低 | 可维护性 | market_price_service.py:472-476；SalesSection.vue:404-424 | 后端 4 次 `distinct(...)` 调用、前端 4 个 handler 结构重复。当前规模可接受，再加维度会线性膨胀。 | ① 后端循环 `for col in [...]`；② 前端统一 `onCascadeChange(level)` 按层级清空下游 + `scheduleFetch`。可选重构。 | Cody（重点 7） |
| 6 | 🟢 低 | 健壮性/记录 | market_price_service.py:443 | `cascade_active` 用 `any(v ... if v)`；前端 `loadCascadeOptions` 始终传 `dataSource=SALES_PRICE_SOURCES`（非空），故前端入口 cascade_active 恒 True，factory_code 的 `exclude_sentinel='-'` 恒生效（符合预期）；`cascade_active=False` 分支仅后端纯无参调用可达。 | 无需修改；仅记录行为，便于后续维护理解。 | Cody（重点 5） |

### 主理人复核（数据级验证，针对 #2）

- **孤儿行核查**：`SELECT COUNT(*) FROM prices p WHERE NOT EXISTS (SELECT 1 FROM products pr WHERE pr.sku_code=p.sku_code)` → **0 行**。即所有 `prices.sku_code` 均能在 `products` 找到匹配。
- **反向孤儿核查**（决定 INNER JOIN 是否丢维度）：对比"独立表 DISTINCT"与"INNER JOIN DISTINCT"的去重结果：
  - `product_category`：4 / 4，丢失 0
  - `origin`：30 / 30，丢失 0
  - `product_name`：315 / 315，丢失 0
  - `factory_code`：381 / 381，丢失 0
- **调用方扫描**：无参 `/distinct-all` 另有 5 处前端调用（`useMarketFilters.ts:399`、`useMarketPriceTab.ts:47`、`useMooketMacroTab.ts:41`、`beefo-data.ts:214`、`market-data.ts:230`）+ 3 个后端测试。因上述维度去重结果零差异，这些调用方**不受影响**。
- **结论**：#2 在真实数据上**无任何行为变化**，可不必改动；仅保留为"已知行为说明"。

---

## 🏗️ 架构影响评估

- **无重大架构变更**：本次为既有"品类→厂号/产地级联 + 单价自动取数"模式的扩展（新增产品名称第 4 级 + 默认品类=牛产品），沿用已确立的 `@change` 触发取数 / 程序化回填不 emit change 的编辑保护机制。
- **后端改动局部**：`get_distinct_all` 由全局扁平去重升级为支持级联参数（JOIN products+prices + `filters_except` 分面收窄），非级联维度保持原行为，接口向后兼容（无参调用语义不变，已验证）。
- **数据流串联**：上调 `/distinct-all`（带级联参数）动态收窄各下拉选项 → `ProfitFormDialog` 挂载及 `category/origin/factoryCode` 变化时 `watch` 刷新选项 → `SalesSection` 逐级选择并程序化清空下游 → 末级产品名称齐备后四者齐全触发 `getMarketPrices`（原生支持 product_name 过滤）取最新一期三源均值填入销售单价。
- **风险点**：仅 #2 一项与历史调用相关，已数据级排除影响（见上）。

---

## 🧪 测试覆盖评估

| 验证项 | 命令 / 方法 | 结果 |
|--------|------------|------|
| 后端语法 | `python -m py_compile market_price_service.py market_price_controller.py` | ✅ 退出码 0（PY_COMPILE_OK） |
| 前端类型 | `npx vue-tsc --noEmit` | ⚠️ 退出码 2，但全部 11 条错误位于 `cattle-global` 模块（预存错误，与本次无关）；本次改动 6 文件零新增类型错误 |
| #2 数据级验证 | sqlite DISTINCT 对比 + 孤儿行计数 + 调用方扫描 | ✅ 零丢失，其他调用方不受影响 |
| 编辑模式保护（静态） | 读 `fillFormData` 回填逻辑 | ✅ 程序化赋值不 emit change，保留单价 |
| 编辑模式保护（运行时） | 浏览器实操点检 | ⏳ 建议一次（非阻塞） |

> 注：既有后端测试 `test_routers_market.py` / `test_routers_boost.py` / `test_routers_coverage_boost.py` 中 `test_get_distinct_all*` 仍覆盖无参路径，因零差异不受影响，但未在本轮专门新增级联参数测试用例（见行动项）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | #1 性能优化：后端对固定维度（data_source/feeding_mode/supply_type/price_type/currency_type/grade + 5 个 macro*）做同进程 memo 缓存，或在无 cascade 参数时只算一次；或拆出级联专用轻量端点 | 实现工程师 / Archi | P2 | 后续迭代 |
| 2 | 编辑模式浏览器点检：打开一条已保存记录，确认 `productName` 与 `unitPrice` 均正确回填且单价未被自动取数覆盖（逻辑已静态确认，建议实操一次） | QA / 用户 | P2 | 合入前 |
| 3 | #3 安全一致性：级联查询拼接后对 WHERE 片段调用 `validate_where_clause(w)`，与 `query_products`/`query_prices` 保持一致 | 实现工程师 | P3 | 后续迭代 |
| 4 | #4 注释修正：将"按除自身以外的上游条件收窄"改为"按除自身外的其他已选条件（含下游）做分面收窄" | 实现工程师 | P3 | 后续迭代 |
| 5 | #5 可选重构：后端 `for col in [...]` 循环、前端统一 `onCascadeChange(level)` 抽公共逻辑，降低维度膨胀时的维护成本 | 实现工程师 | P3 | 后续迭代 |
| 6 | 补充级联参数单测：为 `get_distinct_all` 新增带 `product_category/origin/factory_code/product_name` 的收窄断言用例 | 测试专家 | P3 | 后续迭代 |

---

## ⚠️ 待完善 / 已知局限

- #1 性能冗余当前不构成功能缺陷，仅在大表联动多次时扫描成本上升；列为后续优化。
- #2 已验证零影响，但若未来数据出现孤儿 `sku_code`（prices 无 products 匹配，或 products 有但 prices 无价格记录），INNER JOIN 分支会丢失对应维度值；建议数据写入层保证 sku_code 一致性，或监控孤儿行。
- 前端 `vue-tsc` 退出码 2 为 `cattle-global` 模块**预存错误**，与本次改动无关，不计入本次回归。
- 编辑模式保护基于"Element Plus `@change` 仅用户交互触发"的框架约定，未在自动化测试中覆盖，建议手动点检（行动项 2）。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：《销售信息区块"四级级联筛选"改造代码审查报告》—— 6 项发现（2 中 / 4 低），评级 🟡 有条件通过，含审查重点逐项核对与需运行时验证条目。
- 实现工程师（impl-profit-sales-cascade）原始产出：8 文件改动清单 + `py_compile` 通过 + `vue-tsc` 零新增错误汇报。
- 主理人（Zhen）复核产出：sqlite 孤儿行计数（0）、INNER JOIN 前后四维去重对比（零丢失）、无参调用方扫描（5 处前端 + 3 处后端测试，均不受影响）。
- 数据库：`C:\Users\Scarcity\Desktop\Data-analysis\data\app\market_prices.db`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
