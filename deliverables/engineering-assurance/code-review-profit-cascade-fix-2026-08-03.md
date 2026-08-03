# 销售信息四级级联筛选 — 审查发现修复复审报告

**日期**：2026-08-03
**工作流**：1（全面代码审查）
**参与成员**：Cody（代码审查师 code-reviewer）、实现工程师 impl-cascade-fix

---

## 📌 TL;DR（执行摘要）

- 整体结论：上一轮审查发现的 #1–#5（#6 仅记录无需改）**已全部修复**，科迪独立复审评级 **🟢 通过**，无严重/高危阻断项。
- 严重度分布：原发现 🔴0 / 🟠0 / 🟡2 / 🟢3（已全修闭环）；复审新发现 F1–F5：🟡3 / 🟢2（均为非阻塞建议）。
- 阻塞 / 非阻塞：**非阻塞，可合入**。
- 关键验证：py_compile 0 错误；vue-tsc 改动文件 0 新增错误；真实库调用对比确认无参==独立表全量、带参分面收窄为子集、缓存命中跳过 11 条重算（首 2.86s → 缓存命中 0.031s）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 5 条（F1–F5，均非阻塞） |
| 建议下一步 | 可合入；F1/F4/F5 可顺手修，F2/F3 需产品/配置决策 |

---

## 🔍 审查发现（按严重度排序）

### A. 原审查发现修复确认（#1–#5，已闭环）

| # | 原严重度 | 类别 | 文件 | 修复内容 | 复核结论 | 来源 |
|---|--------|------|------|----------|----------|------|
| 1 | 🟡中 | 性能 | market_price_service.py | 固定维度（11 项）加模块级 TTL=300s 缓存 `_FIXED_DISTINCT_CACHE`，命中跳过重算 | ✅ 实测命中跳过 11 条 DISTINCT（首 2.86s → 缓存 0.031s） | Cody |
| 2 | 🟡中 | 兼容 | market_price_service.py | 无参分支恢复独立表 DISTINCT（products/prices 全量），仅级联激活走 JOIN | ✅ `git show HEAD:` 比对确认与原实现逐列等价，factory_code 无参含 `'-'` | Cody |
| 3 | 🟢低 | 安全 | market_price_service.py | 级联 JOIN 分支拼接 where 后调 `validate_where_clause` | ✅ 文件确有 import，仅 JOIN 分支调用，正则不误拒合法列名 | Cody |
| 4 | 🟢低 | 文档 | market_price_service.py | 注释改为"分面（faceted）收窄：按除自身外的其他已选条件（含下游维度）过滤" | ✅ 与 `filters_except` 含下游列行为一致 | Cody |
| 5 | 🟢低 | 可维护 | market_price_service.py + SalesSection.vue | 后端 `cascade_cols` 列表循环；前端 `CASCADE_FIELDS` + `clearDownstream` 统一 handler | ✅ 签名对齐、结果等价；前端程序化赋值不 emit change，编辑保护无回归 | Cody |

### B. 复审新发现（F1–F5，非阻塞建议）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
|---|--------|------|---------|----------|----------|------|
| F1 | 🟡中 | 健壮性 | market_price_service.py:439-441,463 | 缓存命中返回同一对象，`res.update` 浅拷贝，调用方与缓存共享内部 list 引用；并发刷新为两段赋值（先 data 后 ts） | 返回前防御性拷贝（deepcopy 或每 list `list(v)`），可选加 `threading.Lock` 保护刷新段 | Cody |
| F2 | 🟡中 | 兼容 | SalesSection.vue:341-355 | 旧 3 级记录（缺 productName）编辑时单价保留，但改动任一筛选后需选满 4 字段才取数 | 与产品确认旧记录兼容策略，必要时 fillFormData 提示补选或做迁移 | Cody |
| F3 | 🟡中 | 新鲜度 | market_price_service.py:409-410 | TTL=300s，爬虫重导 DB 后筛选项下拉最多滞后 5 分钟 | TTL 提为可配置常量/环境变量，或提供缓存失效入口 | Cody |
| F4 | 🟢低 | SQL一致 | market_price_service.py:511-512,516-517 | `exclude_sentinel='-'` 以 f-string 拼入 SQL（硬编码常量，安全但不符模块"值一律参数化"规范） | 改为 `AND {col} != ?` + `params.append('-')` | Cody |
| F5 | 🟢低 | 清洁度 | SalesSection.vue:295 | `watch` 在 import 中未使用（死代码，eslint-disable 掩盖） | 移除未用 `watch` 引入 | Cody |

---

## 🏗️ 架构影响评估

无架构变更。本次仅为审查发现收尾修复，不涉及服务边界/数据模型调整。级联取数仍走既有 `getMarketPrices`（已原生支持 product_name 过滤）。

## 🧪 测试覆盖评估

- 后端 `py_compile`：market_price_service.py / market_price_controller.py 均 PASS。
- 前端 `vue-tsc --noEmit`：退出码 2，全部错误位于预存 cattle-global 模块；`SalesSection.vue` **0 新增错误**。
- 运行时 DB 实测（连 `data/app/market_prices.db` 调 `get_distinct_all`）：
  - 无参（历史分支）→ 独立表全量：product_category=4 / origin=29 / factory_code=380 / product_name=315，11 个固定维度齐全。
  - 带参（cascade_active，product_category='水产品'）→ 各级收窄为子集：origin 29→3、factory_code 380→3、product_name 315→5（product_category 自身不变 4）。
  - 二次无参 → `r1 == r3`（True）且缓存 ts 不变（命中，未重算），耗时 0.031s。无跨调用方污染、缓存确实跳过重算。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | F1：固定维度返回前防御性拷贝，消除共享可变全局缓存隐患 | 实现 | P2 | 跟修轮次 |
| 2 | F2：与产品确认旧 3 级记录在 4 级改造下的兼容策略 | 产品+实现 | P2 | 决策后 |
| 3 | F3：TTL 提为可配置常量或加缓存失效入口 | 实现 | P2 | 跟修轮次 |
| 4 | F4：exclude_sentinel 改为参数化 `?` 拼法 | 实现 | P3 | 跟修轮次 |
| 5 | F5：移除 SalesSection.vue 未使用的 `watch` import | 实现 | P3 | 跟修轮次 |

---

## ⚠️ 待完善 / 已知局限

- F2 需业务决策（旧 3 级记录兼容），无法单方面代码修复。
- F3 为设计权衡，当前 TTL=300s 与"分析工具单次进程内数据基本不变"一致，非缺陷。
- 代码未提交 git。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：本轮复审报告（🟢 通过 + F1–F5 非阻塞建议）
- 实现工程师 impl-cascade-fix 原始产出：#1–#5 修复说明 + py_compile / vue-tsc / DB 调用对比验证
- 历史：code-review-profit-sales-cascade-2026-08-03.md（本轮修复对象的上轮审查报告）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
