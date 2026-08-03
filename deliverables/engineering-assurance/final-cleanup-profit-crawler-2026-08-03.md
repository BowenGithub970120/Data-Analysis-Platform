# 利润分析 & 爬虫注册表 — 遗留项全面修复报告

**日期**：2026-08-03 **工作流**：工作流 1（全面代码审查）+ 遗留项修复 **参与成员**：Cody（代码审查师）、impl-profit-cleanup、impl-crawler-cleanup

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：利润分析「销售单价自动取数」和爬虫注册表「并发崩溃修复」两个模块的 **全部 P1/P2 遗留项（7 项）已彻底修复并通过验证**
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项（全部关闭）
- 非阻塞：无阻塞项，可合并
- 验证覆盖：vue-tsc（0 新增错误）、py_compile（5/5 OK）、并发回归测试（2/2 PASSED）

---

## 🎯 核心结论卡片

| 项目       | 内容               |
| ---------- | ------------------ |
| 整体评级   | 🟢 通过            |
| 阻塞项数量 | 0                  |
| 关键行动项 | 0 条               |
| 建议下一步 | 合并代码，准备部署 |

---

## 🔍 利润分析侧 — 4 项修复

### 项 1（P1）：数据量截断风险 ✅

**问题**：`getMarketPrices({ pageSize: 10000 })` 当综合价格数据超过 10000 条时，品类/厂号/产地下拉选项会被截断。

**修复**：

- `ProfitFormDialog.vue:171`：`getMarketPrices` → `getMarketPriceDistinct`
- `ProfitFormDialog.vue:314-323`：从 `getMarketPriceDistinct()` 返回的 `distinct.product_category`、`distinct.factory_code`、`distinct.origin` 直接赋值

**影响**：后端已提供去重 API，不再有分页截断风险。

---

### 项 2（P2）：清理冗余 as 断言 / 可选链 ✅

**问题**：`SalesSection.vue:345` 使用 `(res?.data || []) as MarketPriceRecord[]`，其中 `as` 断言和 `?.` 可选链均为冗余。

**修复**：

- `SalesSection.vue:345`：`const rows = (res?.data || []) as MarketPriceRecord[]` → `const rows = res.data || []`

---

### 项 3（P2）：统一 factoryCode 类型 ✅

**问题**：`types.ts:118` 中 `factoryCode: string | null`，但 solver 中用了 `factoryCode: null`，类型不一致。

**修复**：

- `types.ts:118`：`factoryCode: string | null` → `factoryCode: string`
- `multiVariableSolverV2.ts:212`：`factoryCode: null` → `factoryCode: ''`

---

### 项 4（P2）：修正取数注释 ✅

**问题**：注释写的是"向前填充"，但实际逻辑是"自动跳过无价格日期，三源取均值"。

**修复**：

- `SalesSection.vue:351-352` 注释：更正为描述实际行为（跳过无价格日期 + 三源均值）
- `SalesSection.vue:367` priceSource 字符串：更正为「三源均值」

---

## 🔍 爬虫注册表侧 — 3 项修复

### 项 5（P2）：启动期 eager import 消除硬编码双点导入 ✅

**问题**：`services.py` 和 `controllers_process.py` 中硬编码了两行 `import backend.crawlers.miniapp.xxx_crawler`，新增爬虫需手动添加 import。

**修复**：

- `backend/crawlers/miniapp/__init__.py`：新增 `pkgutil.iter_modules` 自动发现 `*_crawler` 模块
- `services.py:415-416`：两行硬编码 import → 一行 `import backend.crawlers.miniapp`
- `controllers_process.py:351-352`：同上

---

### 项 6（P2）：补线程安全契约注释 ✅

**问题**：`snapshot_registry()` 函数缺少使用说明，开发者可能不知道必须通过快照函数访问注册表。

**修复**：

- `base_crawler.py:25`：新增线程安全契约注释块，明确禁止直接遍历 `CRAWLER_REGISTRY`

---

### 项 7（P2）：补并发回归测试 ✅

**问题**：并发修复缺少回归测试，无法防止回归。

**修复**：

- 新建 `backend/tests/test_crawler_registry_concurrency.py`
  - `test_concurrent_snapshot_and_register`：4 组 snapshot + register 工作线程并发 50 轮
  - `test_snapshot_includes_all_registered`：快照完整性校验

---

## 🧪 验证结果汇总

| 验证项           | 结果                        |
| ---------------- | --------------------------- |
| 利润分析 vue-tsc | 4 个修改文件 0 新增类型错误 |
| 爬虫 py_compile  | 5/5 文件 OK                 |
| 爬虫并发测试     | 2/2 PASSED（0.23s）         |

---

## ✅ 行动清单

| #   | 行动                | 负责角色   | 紧急度 | 状态      |
| --- | ------------------- | ---------- | ------ | --------- |
| 1   | 利润分析 4 项修复   | 前端       | P1-P2  | ✅ 已完成 |
| 2   | 爬虫注册表 3 项修复 | 后端       | P2     | ✅ 已完成 |
| 3   | 代码合并            | 工程负责人 | P0     | ⬜ 待执行 |

---

## ⚠️ 待完善 / 已知局限

- 利润分析 `getMarketPriceDistinct()` 依赖后端 API 提供去重数据，若后端接口变更需同步更新
- 爬虫并发测试仅覆盖 snapshot 场景，未覆盖 `CRAWLER_JOBS` 的并发安全（当前无并发访问）
- vue-tsc 仍有 4 个预存错误（cattle-global 模块），不在本次修复范围内

---

## 📚 数据来源 & 成员产出索引

- 科迪（代码审查师）一审：`code-review-profit-sales-unitprice-2026-08-03.md`（2🔴 + 3🟠 + 2🟡）
- 科迪二审：`code-review-crawler-registry-2026-08-03.md`（0🔴 + 1🟠 + 0🟡）
- impl-profit-cleanup：4 项修复（P1: 数据截断, P2: as断言/类型统一/注释）
- impl-crawler-cleanup：3 项修复（P2: eager import/安全注释/回归测试）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
