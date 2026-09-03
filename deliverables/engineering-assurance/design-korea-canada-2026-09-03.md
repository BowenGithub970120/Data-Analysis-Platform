# 架构设计正式结论汇编：韩国跨源接线 + 加拿大 4 表前端接线

**日期**：2026-09-03 **工作流**：系统设计（SOP-2 变体） **参与成员**：Archi（架构师，正式产出 `design-korea-canada-adr004-2026-09-02.md`）／主理人（Zhen，汇编 + 实测复核） **关联**：`root-cause-e2e-gaps-2026-09-02.md`（行动项 5/6）；骨架 `design-skeleton-korea-canada-2026-09-02.md`（已被本结论取代）

---

## 📌 TL;DR（执行摘要）

- Archi 已正式落定两项设计，并**实测纠正骨架 3 处假设**（Section 映射、FAOSTAT 过滤器写法、ca1-ca4 已存在）。
- **主理人复核发现 Archi 一处证据误判但结论不变**：`faostat_trade.country_code='410'`（韩国）实际有 62 行贸易数据（Archi 原 SQL 误用 `area`/`area_code` 列名导致误判为 0 行）；但这是贸易流，S2/S3/S4 所需的产销/存栏平衡表（QCL/QI）在 `cattle_fao.db` 不存在、`fao_prices` 韩国 0 行 → 「S2/S3/S4 无法从 FAOSTAT 出数」结论成立，设计（显式空态、不伪造）仍正确。
- 加拿大 4 表 ADR-004 已写：通用 StatCan cube extractor + 牛类隔离 + `ca1-ca4` 已存在、后端无需改。
- 严重度分布：🔴0 / 🟠0 / 🟡设计类 2 项（含 ⏳ 需 lead 拍板）。**阻塞项：0**。
- 整体评级：🟡 有条件通过（设计完成；lead 拍板项均非阻塞，默认推荐即可直接实现）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                      |
| ---------- | ------------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（设计完成；lead 拍板项均非阻塞）                            |
| 阻塞项数量 | 0                                                                         |
| 关键行动项 | 实现 Task A（受 A.6 gate）／Task B（受 B.6 gate）／Cody 审查 + Tessa 测试 |
| 建议下一步 | lead 就 A.6 / B.6 拍板 → 主理人实现 → Cody 审查 + Tessa 测试              |

---

## 🅰️ 任务 A — 韩国 S2/S3/S4 跨源接线（含口径标注）

### 需求与目标

韩国 Tab 的 S2(养殖/inventory)、S3(屠宰/slaughter)、S4(消费/price+futures) 当前无数据。目标：补跨源拉取链路 + 口径标注 + 降级空态，严守 ADR-001（不伪造）。

### 高层设计（✅ 已确认）

- **Section→指标映射**（实测 `chain-sections.ts:290-333` 固定 5 段）：S2=inventory(FAOSTAT)／S3=slaughter(FAOSTAT)／S4=price+futures(COMTRADE)／S5=trade+imports(COMTRADE)。（纠正骨架"S2=price"假设）
- **FAOSTAT 过滤器写法**（纠正骨架误写 `sourceDb:'faostat'`）：`{ sourceDb:'fao', tableName:'fao_prices', column:'area', value:'Republic of Korea' }`，与现有国家一致。
- **口径徽标**：复用既有 `MidstreamCard.badge` + `CountryEmptyState`（5 变体已存在），每条跨源 chart 加 `NON_OFFICIAL_BADGE='非官方口径'` 常量（加 `midstream-labels.ts`）。
- **降级策略**：FAOSTAT/COMTRADE 不可达或 0 行 → `cross-source`/`db-missing` 空态；`fetchCrossSourceData` 的 `errors[]` 不被吞。

### ADR（隐含）

沿用 ADR-001（SILENT-ZERO-GUARD）+ 口径标注硬约束；不新增 `any`（ADR-003）。

### 可运维性 / 测试策略 / 文档结构

- 运维：空态文案集中常量管理；不改后端。
- 测试（待 Tessa）：空态触发、errors[] 消费、徽标渲染、eslint/any 校验。
- 文档：`midstream-labels.ts` 增常量即文档。

### 风险与权衡

- **真实数据源缺口**：韩国 FAOSTAT 产销/存栏表不存在 → S2/S3/S4 只能空态（见 A.6 拍板）。
- **主理人复核修正**：Archi 称 `faostat_trade` 韩国 0 行系 SQL 列名错误；实测 `country_code='410'` 有 62 行贸易数据，但属 S5 贸易流，不改变 S2/S3/S4 结论。

### 关键文件改动清单（✅ 可落地）

| 文件 | 改动 |
| --- | --- |
| `src/utils/cattle-global/fetcher.ts` | `CROSS_SOURCE_FILTERS.korea` 增 1 条 fao 过滤器 |
| `src/utils/cattle-global/midstream-labels.ts` | 增 `NON_OFFICIAL_BADGE` 常量 |
| `src/views/.../composables/use-inventory/use-production/use-slaughter-charts.ts` | korea 跨源 card 加 badge + 空态 |
| `use-midstream-cards.ts` | 无需改（korea 段由 KOREA_CHAIN_SECTIONS 驱动） |

---

## 🅱️ 任务 B — 加拿大 4 表前端接线（ADR-004）

### ADR-004 全文

见 Archi 正式产出 `design-korea-canada-adr004-2026-09-02.md` 第 160-303 行（已含背景/选项/决策/影响/归属/归一化/隔离/接入点/风险/验收）。

### 高层设计摘要（✅ 已确认）

- **决策**：通用 StatCan cube extractor `extractStatcanCube(config)`（输入 tableName/dateCol/granularity/dimCols/cattleFilter/agg）+ 每表 1 配置（非 4 专属）。
- **4 表归属**（纠正骨架"填 S2/S3/S4"假设）：`cattle_farm_meat_prod`→S1 生产；`cattle_supply_balance`→S1 供给平衡（仅 2016 单年结构卡）；`cattle_beef_trade`→S5 库存/贸易；`frozen_meat_stocks`→S5 库存（合并）。**S2/S3 由既有 `cattle_inventory`/`canada_federal_slaughter_*` 覆盖，不在本任务**。
- **日期归一化**：月表→`YYYY-MM`、年表→`YYYY`，不伪造日级（守铁律）。
- **非牛隔离**：`cattleFilter` 集中过滤（`frozen_meat_stocks` 仅 Beef*/Veal*；`cattle_beef_trade` 仅 Beef\*/Total veal；`cattle_supply_balance` 仅牛类 Farm_type）。
- **接入点**：`ca1-ca4` 已存在于 `ORIGINAL_ORDER`（`use-midstream-cards.ts:53-56`）、`CANADA_CHAIN_SECTIONS` 已用通用组件、后端 `canada_router` 端点已存在 → **无需新增 key / 无需改后端**。

### 关键文件改动清单（✅ 可落地）

| 文件 | 改动 |
| --- | --- |
| `src/utils/cattle-global/extractors-extended.ts` | 新增 `extractStatcanCube` + 4 配置（含 cattleFilter） |
| `src/utils/cattle-global/country-aggregator.ts` | 注册 4 提取结果（仿 :320-321） |
| `src/utils/cattle-global/midstream-labels.ts` | 确认 `ca1-ca4` 标签（title/unit/source=StatCan/频率） |
| `fetcher.ts` | ⏳ 5 张 `statcan_*` 是否加 `SKIP_TABLES`（待 B.6 拍板） |

---

## 🔎 主理人实测复核备注（重要）

| 复核项 | Archi 原始表述 | 主理人实测 | 结论影响 |
| --- | --- | --- | --- |
| `faostat_trade` 韩国数据 | 「韩国(410) 0 行，仅朝鲜 408」 | `country_code='410'` → **62 行**（贸易流）；`country_code='408'` → 38 行 | Archi SQL 误用 `area`/`area_code` 列名致误判；但 62 行是 S5 贸易流，不改变 S2/S3/S4 结论 |
| `fao_prices` 韩国数据 | 「0 行」 | `area='Republic of Korea'`/`'410'` → 0 行（确认） | 一致，S2/S3/S4 确无源 |
| FAOSTAT QCL/QI 表 | 「不存在」 | `cattle_fao.db` 仅 `fao_prices`+`faostat_trade`，无 QCL/QI（确认） | 一致，产销/存栏平衡表缺失 |
| `cattle_supply_balance` | 「仅 2016 单年、含非牛」 | 主理人 PRAGMA 同结论（确认） | 一致 |

> 复核结论：Archi 设计（S2/S3/S4 显式空态、不伪造）在修正证据后**依然成立**；实现可照常推进。

---

## ✅ 行动清单（按优先级）

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | Task A 实现：CROSS_SOURCE_FILTERS.korea 增 fao 过滤器 + 口径徽标 + 空态 | 主理人 | P1 | ⏳ 待 A.6 拍板（默认 C 无需代码变更） |
| 2 | Task B 实现：extractStatcanCube + 4 配置 + aggregator 注册 + label | 主理人 | P1 | ⏳ 待 B.6 拍板（默认推荐可直接实现） |
| 3 | Cody 代码审查（any 标注 ADR-003）+ Tessa 测试策略（空态/混合粒度） | Cody / Tessa | P2 | 实现阶段 |
| 4 | **lead 拍板 A.6 / B.6**（见下） | lead（用户） | P0（决策） | ⏳ 待用户 |

---

## ⚠️ 待完善 / 已知局限（⏳ 需 lead 拍板）

**A.6 韩国 FAOSTAT 数据缺失根因决策**（三选一，默认 C）：

- **A. 重新纳入 FAO**：410 加入 `FAO_AREA_CODES` 并重跑 `fetch_fao` → S2/S3/S4 出数；但**与 2026-08-27 数据红线冲突**，需 lead 显式豁免 + 标「非官方口径」。
- **B. 接 KREI 真实源**：扩展 `korea_krei.py` 实现 S2/S3/S4 官方数据，工程量大但最合规。
- **C. 接受显式空态（默认推荐）**：S2/S3/S4 显示 `db-missing`「指标待补—韩国官方源接入中」，完全合规 ADR-001。

**B.6 拍板项**（默认推荐均非阻塞）：

- `cattle_supply_balance` 仅 2016 单年 → 单年结构卡（标注"数据截至 2016"）vs 降级空态。
- `ca2` 错误绑定 `production.weekly`(US MARS) → 重绑加拿大周度源 vs 置 `db-missing` 空态。
- 5 张 `statcan_*` 是否加 `SKIP_TABLES`（省带宽+防误接，DB 保留只读）。

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）正式产出：`deliverables/engineering-assurance/design-korea-canada-adr004-2026-09-02.md`（含 ADR-004 全文 + 任务 A/B 完整设计 + 验收 checklist）
- 主理人（Zhen）骨架（已被取代）：`design-skeleton-korea-canada-2026-09-02.md`
- 主理人实测复核：`data/cattle_global/cattle_fao.db`（faostat_trade/fao_prices PRAGMA）、`data/cattle_global/cattle_canada.db`（4 表 PRAGMA）
- Cody（代码审查师）／Tessa（测试专家）产出：待实现阶段补充

---

> 本报告由工程保障团队主理人（Zhen）汇编，关键架构决策以 Archi 正式产出为准，须经人类工程负责人（lead）就 ⏳ 拍板项签字后由主理人实现。
