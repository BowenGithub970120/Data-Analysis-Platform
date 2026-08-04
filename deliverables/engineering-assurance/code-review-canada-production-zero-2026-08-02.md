# 加拿大 Tab 牛肉产量图「数据为 0」缺陷审查与修复

**日期**：2026-08-02 **工作流**：工作流 1（综合代码审查）/ 缺陷修复 **参与成员**：Cody（代码审查师）、Zhen（工程督导，编排与修复实施）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：加拿大 tab「牛肉产量」(`production.area`) 图因 `extractSlaughterProduction` 的 `case 'canada'` 分支将 `production` 硬编码为 `0`，渲染出一条贴 0 轴的假零线，已被用户发现并报告。
- **严重度分布**：🔴严重 1 项 / 🟠高 1 项 / 🟡中 0 项 / 🟢低 1 项
- **根因**：前端聚合层硬编码 0（非数据缺失）；下游 `dualLine` 的「产量」系列因 `filter(r => r.value > 0)` 被静默丢弃。
- **修复**：改为使用联邦检疫屠宰头数（`canada_federal_slaughter_monthly`，meta `production.unit='头'`）作为头数级牛肉产量；`inventory` 改为 `statcan_cattle_inventory` 年度结转；`hasProductionArea` 守卫加 `.some(r => r.value > 0)` 防御性校验。
- **阻塞 / 非阻塞**：非阻塞，已提交（commit `55630c2e`）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                |
| ---------- | ------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（修复已落地，但需用户知悉加拿大无吨级胴体产量数据源） |
| 阻塞项数量 | 0                                                                   |
| 关键行动项 | 2 条（见下方行动清单）                                              |
| 建议下一步 | 若需吨级产量，需新增 AAFC 红肉/牛肉产量采集器或派生 head×胴体重量   |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性/数据完整性 | `src/utils/cattle-global/extractors-core.ts:496` | `case 'canada'` 中 `production: 0` 硬编码，导致 `production.area`（牛肉产量图）渲染假零线 | 改用真实头数级产量（联邦检疫屠宰头数） | Cody |
| 2 | 🟠高 | 数据缺失 | `extractors-core.ts:1327` + `:496` | `dualLine` 的「产量」系列全 0 被 `filter(r=>r.value>0)` 静默丢弃 | 同上，修复后自动恢复 | Cody |
| 3 | 🟢低 | 潜在隐患 | `extractors-core.ts:497` | `inventory: 0` 与真实 `statcan_cattle_inventory` 不一致（当前未被图表消费） | 改为年度结转真实存栏 | Cody |

### 受影响图表（精确消费者）

| 图表 | 消费位置 | 影响 |
| --- | --- | --- |
| `production.area` 牛肉产量 | `CountryUpstreamSection.vue:162-167, 572-576` → `extractProductionArea` | `hasProductionArea` 守卫仅判 `.length>0`（恒真）→ 渲染**假零线**（用户报告的现象） |
| `production.dualLine` 产量系列 | `use-inventory-charts.ts:46-65` → `extractDualLine` | 全 0 → 系列**被静默丢弃**，加拿大仅显示屠宰量+存栏量 |
| `midstream.inventory` 存栏量 | `CountryMidstreamSection` → `extractInventory` | **不受影响**（已正确读 `statcan_cattle_inventory`，11,135,000 头） |

---

## 🏗️ 数据源核查（关键结论）

Cody 全库扫描 `cattle_*.db` 确认：**任何已加载库中均不存在加拿大「牛肉产量(吨)」表**。

- `statcan_cattle_supply_disp`（GEO='Canada'）仅有 `Total supply of cattle` / `Total disposition of cattle`（均为 `UOM=Head`），**无 Production 行、无吨级字段** → 不能作为产量来源（重新指向此表无效）。
- `statcan_cattle_inventory`（GEO='Canada'，2,235 行）真实非空 → 存栏量正确。
- `canada_federal_slaughter_monthly`（Cattle 商品，2,130 行）头数真实非空 → 作为头数级牛肉产量来源（与 meta `production.unit='头'` 一致）。

**修复策略**：诚实呈现真实数据 —— 头数级牛肉产量 = 联邦检疫屠宰头数（商业牛肉产量在头数口径下即等于屠宰头数）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | `extractSlaughterProduction` canada 分支 `production` 由 0 改为联邦屠宰头数（已实现） | Zhen | P0 | 2026-08-02 已提交 |
| 2 | `hasProductionArea` 守卫加 `.some(r=>r.value>0)` 防御空序列误渲染（已实现） | Zhen | P1 | 2026-08-02 已提交 |
| 3 | 若业务需吨级产量，新增 AAFC 红肉/牛肉产量采集器或 head×胴体重量派生 | 用户/数据工程 | P2 | 待评估 |

---

## ⚠️ 待完善 / 已知局限

- 加拿大产量图（头数）与屠宰量图（头数）数值完全相同，因头数口径下二者等价；图表分别冠以「牛肉产量」「屠宰量」标签，用户阅图时知悉即可。
- `inventory` 年度数据按月向前结转（Jan 1 时点），月度间为常量，符合库存存量语义。
- 提交说明：本次修复随 commit `55630c2e`（BrazilCollector B3 适配器集成 + ruff 格式修正）一并入库，commit message 未单独点名加拿大修复。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：根因定位 + 受影响图表表 + 数据源核查（确认无吨级产量表、re-point supply_disp 无效、federal slaughter 可作头数产量）。
- Zhen（工程督导）修复实施：`extractors-core.ts` canada 分支 + `CountryUpstreamSection.vue` 守卫。
- 验证：以真实 DB 模拟提取，production 值域 147,587–390,637 头/月（非 0），inventory 结转 11,135,000 头；ESLint 0 error。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
