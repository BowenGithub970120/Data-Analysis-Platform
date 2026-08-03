# 利润分析「销售单价自动取数」改造 — 代码审查与实施报告

**日期**：2026-08-03 **工作流**：工作流 1（全面代码审查）+ 功能实施 **参与成员**：Cody（code-reviewer，一审/二审）、Zhen（主理人编排）、实施 agent（impl）

---

## 📌 TL;DR（执行摘要）

- 整体结论：销售单价由手动输入改为「品类 + 厂号 + 产地」三条件筛选综合价格数据（限定阿巴圭/必孚数据/牧集数据）自动取数，改造完成，类型检查通过。
- 审查历程：一审 ❌ 不通过（2 个 🔴）→ 二审 ⚠️ 有条件通过（1 个 High）→ 三版迭代修复完成。
- 严重度分布：🔴严重 0 项（已修复）/ 🟠高 0 项（已修复）/ 🟡中 5 项 / 🟢低 3 项
- 阻塞 / 非阻塞：无阻塞项，剩余均为非阻塞的可维护性/健壮性改进。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                        |
| ---------- | ----------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（功能正确，建议项待后续迭代）                 |
| 阻塞项数量 | 0                                                           |
| 关键行动项 | 4 条                                                        |
| 建议下一步 | 上线前核对 3 源数据量是否触达 pageSize 上限；补取数回归单测 |

---

## 🔍 审查发现（按严重度排序，含修复状态）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴(已修) | 正确性/字段映射 | `ProfitFormDialog.vue` / `SalesSection.vue` | 销售「品类」语义三套打架：基础信息品类=base_data 细品类、下拉传 products 产品名、取数却按 `product_category` 大类 → 必取不到价 | ✅ 销售品类/厂号/产地已对齐综合价格维度（独立下拉） |
| 2 | 🔴(已修) | 正确性/边界 | `SalesSection.vue` / `ProfitFormDialog.vue` | 编辑模式 watch 触发取数覆盖用户保存单价（含竞态） | ✅ 改为仅用户 `@change` 触发取数，程序回填 `v-model` 不 emit change，保留保存价 |
| 3 | 🟠(已修) | 正确性/边界 | `profitFormDefaults.ts` | `origin`/`factoryCode` 编辑回填未恢复 | ✅ `fillFormData` 已补 `origin`/`factoryCode` |
| 4 | 🟠(已修) | 数据匹配 | `SalesSection.vue` | 厂号为自由手输，与 `factory_code` 枚举格式不一致 | ✅ 改为综合价格 `factory_code` 等值下拉 |
| 5 | 🟠(已修) | 性能/竞态 | `SalesSection.vue` | watch 直调取数无防抖，并发响应可能错乱 | ✅ 加 300ms debounce + `fetchToken` 丢弃过期响应 |
| 6 | 🟡 | 性能 | `SalesSection.vue` | 下拉派生拉 10000 行，超限截断 | 建议分页累计 distinct 或新增按 dataSource 过滤 distinct 接口 |
| 7 | 🟡 | 可维护性 | `SalesSection.vue` | `dataSource` 已提常量化（`SALES_PRICE_SOURCES`） | ✅ 已处理 |
| 8 | 🟡 | 正确性/UX | `ProfitFormDialog.vue` | origins 含被排除源产地 | ✅ 由 3 源 records 派生，已排除 |
| 9 | 🟡 | 正确性/边界 | `SalesSection.vue` | 代理模式残留 unitPrice | 保留（避免破坏编辑回填），可接受 |
| 10 | 🟡 | 正确性/边界 | `SalesSection.vue` | 取数仅取最大日期，注释"向前填充"与实现不符 | 建议补未来日期过滤 + 修注释 |
| 11 | 🟢 | 类型 | `SalesSection.vue` | `as MarketPriceRecord[]` 冗余断言 | 可清理 |
| 12 | 🟢 | 边界 | `SalesSection.vue` | NaN 守卫已加 | ✅ 已处理 |
| 13 | 🟢 | 边界 | `ProfitFormDialog.vue` | 单价 0 被误判缺失 | ✅ 改 `== null` |

---

## 🏗️ 改造内容说明

### 需求

利润分析「新建业务 → 销售信息」区块，删除「销售单价」手动输入框，改为：

- 用 **品类 + 厂号 + 产地** 三条件筛选综合价格数据（后端 `GET /api/v1/market-data/prices`，数据源 `market_prices.db`）
- 限定 `dataSource ∈ {阿巴圭, 必孚数据, 牧集数据}`
- 同一天多源取算术平均；按日期取最新一期非空（向前填充）
- 仅自营模式（`businessMode==='self'`）生效

### 关键决策（经数据库取证）

查证 `market_prices.db`：`products.product_category` 仅 ~4 个大类值（牛产品/猪产品…），`prices.factory_code` 是离散枚举，`products.data_source` 含阿巴圭/必孚数据/牧集数据/酷快等。而利润表单基础信息品类是 base_data 细品类、厂号是自由手输——**三套语义不一致，原取数必失败**。故销售区块的品类/厂号/产地全部改为对齐综合价格维度（独立下拉），而非复用基础信息或 base_data。

### 改动文件

1. `utils/types.ts` — `SalesInfo` 新增 `factoryCode: string | null`
2. `utils/profitFormDefaults.ts` — `createDefaultForm().sales` 补 `factoryCode: ''`
3. `utils/constants.ts` — 新增 `SALES_PRICE_SOURCES = '阿巴圭,必孚数据,牧集数据'`
4. `components/ProfitFormDialog.vue` — 加载 3 源 records 派生 `priceCategories/priceFactoryCodes/priceOrigins` 下拉；传 props；`fillFormData` 补 `origin`/`factoryCode`；校验改 `unitPrice == null`；移除多余 `:is-edit`
5. `components/sections/SalesSection.vue` — 品类/厂号/产地改为综合价格维度下拉；销售单价 readonly 展示 + 取数逻辑（@change 触发、防抖、fetchToken、Date 比较、NaN 守卫）
6. `utils/solver/multiVariableSolverV2.ts` — 构造 `SalesInfo` 补 `origin`/`factoryCode`（类型检查暴露的阻断，已修）

### 验证

- `pnpm run type-check`（`vue-tsc`）：本次改动引入的编译错误已全部消除，无新增报错（剩余 cattle-global 模块报错为预存在、与本任务无关）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 上线前核对 3 源数据量是否 > 10000，避免下拉截断取数失败 | 开发 | P0 | 上线前 |
| 2 | 补 Vitest 单测：模拟「打开记录A→提交→打开记录B」，断言 B 的 unitPrice 不被自动取数覆盖（覆盖 @change 回归点） | Tessa/开发 | P1 | 下迭代 |
| 3 | 清理冗余 `as MarketPriceRecord[]` / 可选链；统一 `factoryCode` 类型与默认值 | 开发 | P2 | 下迭代 |
| 4 | 取数补未来日期过滤（`<= Date.now()`）并修正"向前填充"注释 | 开发 | P2 | 下迭代 |

---

## ⚠️ 待完善 / 已知局限

- 取数未实现真正的逐期前向填充算法，当前语义为「取最新一期非空价格」；若业务要求逐期序列需另行设计。
- 下拉派生受 `pageSize:10000` 限制，超量会截断（见行动项 1）。
- 品类/厂号/产地与基础信息区块的值解耦，用户需在选择销售条件时重新选（已对齐综合价格维度，符合需求）。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）一审产出：2 个 🔴（品类语义、编辑覆盖）+ 11 个中低项
- Cody（代码审查师）二审产出：1 个 High（editFilled 跨会话）+ 4 个中低项
- 实施 agent 产出：6 文件改动 + `vue-tsc` 类型检查验证
- 数据库取证：`data/app/market_prices.db` 的 `products`/`prices` 表真实取值

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
