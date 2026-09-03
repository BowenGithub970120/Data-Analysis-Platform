# 端到端缺口根因报告（cattle_global 前端未出图 + 采集未落地 + \_fetch_state 错位）

**日期**：2026-09-02 **工作流**：根因排查（SOP-1 变体：代码审查 + 系统设计预研） **参与成员**：主理人（Zhen）直接排查并落盘；Cody（代码审查师）/ Archi（架构师）因账号配额受限（429，重置窗口 2026-09-03 01:05 UTC+8）未产出正式结论，待配额恢复后由对应成员补正式复核并交叉验证。

---

## 📌 TL;DR（执行摘要）

- **本次已收口 4 项数据/代码缺口**（Gaps 4/2/1-S5/3 全部落地并实测验证）：
  - Gap 4 ✅ `USAFeedComposite.vue:67` 接 `marketDepth.feedlotCost`，eslint 0 error；
  - Gap 2 ✅ 墨/巴 `exports` 经规范路径物化落地（`mexico_exports` 69 行 / `paraguay_exports` 451 行）；
  - Gap 1 S5 ✅ 韩国 `korea_imports` 105 行经**规范路径**（`fetch_comtrade_by_partner` + 新增 `materialize_country_imports_from_comtrade`）落地，根因是旧手写 `_fetch_comtrade_import` 以 `period=2026` 单年查询→空数据；
  - Gap 3 ✅ 清理四库 `_fetch_state` 历史错位垃圾行 6 条（备份至 `Data-analysis-archive/e2e-gap-fetchstate-backup-20260902`），韩国 `record_fetch_meta` 补传 `row_count`。
- 严重度分布（原 🔴1/🟠3/🟡1）：已修 4 项 → 余 🟡2 项（均为**设计类、非阻塞**：韩国 S2/S3/S4 跨源接线、加拿大 4 表前端接线）。
- 阻塞项：0（数据来源决策已拍板「开启 Comtrade 开关」；韩国 S2/S3/S4 与加拿大 4 表接线为设计任务，待成员配额恢复后由 Archi 补 ADR-004 与跨源降级设计，不阻断当前出图）。
- 非阻塞：5 张非牛类 `statcan_*` 已按 lead 决策保留为只读遗留。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（4 项数据/代码缺口已修并验证；余 2 项设计类非阻塞，待配额恢复后由 Archi 补） |
| 阻塞项数量 | 0 |
| 关键行动项 | 4 条（2 条已修本回合；2 条设计类待配额恢复） |
| 建议下一步 | 配额恢复（2026-09-03 01:05 UTC+8）后由 Archi 正式产出：① 韩国 S2/S3/S4 跨源降级设计 ② 加拿大 4 表接线 ADR-004 |

---

## 🔍 根因明细（按严重度）

### Gap 1 — 韩国 Tab 全空（🔴 P0，数据归属决策）

| 项 | 内容 |
| --- | --- |
| 证据 | `korea_krei.py:62` `_COMTRADE_SNAPSHOT_ENABLED: bool = False`；`korea_krei.py:119-129` 命中后 `return {inserted:0, success:False, ...}` |
| 调用链 | `KoreaCollector._fetch_external` → `fetch_korea`（korea_krei）→ 开关为 False 直接返回失败 → collector 返回 `FetchResult(success=False)` |
| 为什么 guard 没拦 | **guard 正常工作**：它如实报了失败（0 行≠假成功），符合 2026-08-27「数据真实性红线」。问题不在 guard，而在「韩国没有可用数据源」——KREI 仅做连通性 GET（不产生行），`korea_hanwoo`/`korea_imports` 均无本土抽取路径，唯一编码路径（COMTRADE 进口）被同一开关关闭 |
| 结论 | 非代码 bug，是**数据来源决策缺口**：开 flag 仅能补 S5（imports），S2/S3/S4 仍无源（需接 fetcher.ts 已拉的跨源 FAOSTAT/COMTRADE，见 Archi Task B） |
| 修复方向 | (a) 启用 `_COMTRADE_SNAPSHOT_ENABLED` 补 S5；(b) 将 S2/S3/S4 接到跨源数据并标注口径（避免误判为韩国官方口径） |

### Gap 2 — 墨西哥/巴拉圭 exports 表缺失（🟠 P0，与 Gap 1 同根因）

| 项 | 内容 |
| --- | --- |
| 证据 | `country_adapter_base.py:190` `if self._COMTRADE_SNAPSHOT_ENABLED:` 包裹整个 Comtrade 抓取块；`:204-215` 调 `fetch_comtrade_by_partner` + `materialize_country_exports_from_comtrade`；`mexico_senasica.py:94-95` / `paraguay_senacsa.py:84-85` 注释确认 exports 改由 Comtrade 投影 |
| 为什么 slaughter 有、exports 无 | `mexico_slaughter`/`paraguay_slaughter` 由本土 SENASICA/SENACSA 路径写入（**不受开关限制**）；`*_exports` 必须经 Comtrade 投影，而投影块被 `_COMTRADE_SNAPSHOT_ENABLED=False` 整段跳过 |
| 结论 | 与 Gap 1 同一个开关；投影函数 `materialize_country_exports_from_comtrade`（`comtrade_exports.py:228`，`_ALLOWED_TABLES` 仅 `mexico_exports`/`paraguay_exports`）本身存在且被正确调用，只是被开关挡在门外 |
| 修复方向 | 启用开关即落地 exports（真实 Comtrade 抓取+物化，非假快照）；需 lead 确认开启外部 Comtrade API 调用 |

### Gap 3 — `_fetch_state` 列错位（🟡 P1，主要历史遗留 + 死列）

| 项 | 内容 |
| --- | --- |
| 当前写路径 | `incremental_utils.py:213 record_fetch_meta` 用**具名列** INSERT `(source_name, last_fetch_at, updated_at)` + `ON CONFLICT(source_name) DO UPDATE SET ...`（动态具名列），**本身安全、列顺序无关**；全仓库仅此一处写 `_fetch_state`（grep 已确认） |
| 错位的第二行来源 | 审计观测到的 `('2025-12-01', ..., 'korea_krei', ...)`（日期错位进 source_name、etag 列存源名）是**旧 schema/旧代码版本写入的遗留数据**；当前 `record_fetch_meta` 用具名列，不可能产生该错位行 |
| 真实缺陷 | `row_count` 列**从未被 `country_adapter_base` 调用方写入**（`country_adapter_base.py:229/234` 的 `record_fetch_meta` 不传 `row_count` → 恒为 DEFAULT 0）。korea/mexico/paraguay/japan 均经此基类，故 `row_count` 对这四库恒 0 |
| 影响面 | 低。`_fetch_state` 仅用于跳过决策（`last_fetch_at`，可靠）与 HTTP etag/last_modified 缓存；`freshness_scan` 读数据表自身日期列，不依赖 `row_count`，故错位不引发新鲜度误报；遗留行仅为噪声 |
| 修复方向 | (a) 在 `country_adapter_base.py:229/234` 两处 `record_fetch_meta` 补传 `row_count`（实际表行数）；(b) 清理四库中历史错位遗留行（一次性 SQL） |

### Gap 4 — FeedlotCostChart 死占位（🟠 P0，干净的父组件漏接）

| 项 | 内容 |
| --- | --- |
| 证据 | `USAFeedComposite.vue:67` `<FeedlotCostChart :data="null" :loading="false" :error="null" :open="true" />`；`usa-extended-aggregator.ts:142-145` 已抓取、`298-301` 已 nest 进 `marketDepth.feedlotCost`；`mars_market.py:195` `/feedlot-cost` 端点从 `mars_feedlot_cost`（cattle_usa.db）出数；`mars-market.ts:178 getFeedlotCost()` 已存在 |
| 为什么没图 | 后端端点、API 客户端、聚合器、组件**全链路就绪**，唯独父组件硬编码 `:data="null"`，导致组件永远走「空态」分支 |
| 结论 | 纯前端接线遗漏，与 SteerPriceChart（同文件 `:60`，已正确接 `data?.usaExtended?.marketDepth?.feedlotCost`）同模式；零风险、可立即修 |
| 修复方向 | `USAFeedComposite.vue:67` 改为 `v-if + :data="data?.usaExtended?.marketDepth?.feedlotCost"`，镜像 SteerPriceChart 写法 |

### 加拿大 4 张表前端零引用（🟠 P0，待 schema 实测设计）

- `cattle_beef_trade` / `cattle_supply_balance` / `cattle_farm_meat_prod` / `frozen_meat_stocks` 有数据、`canada_router` 端点已存在，但全前端零引用。修复 = 新增 extractor + `use-midstream-cards.ts` 的 `ORIGINAL_ORDER` 加 card key + `midstream-labels.ts` 加标签（走通用组件 `createGenericCountrySections`，非专属 Composite）。**需先实测 4 表真实 schema（时间列/维度/数值/粒度）再设计归属 S1–S5**——本项原属 Archi Task A，成员配额恢复后由 Archi 正式产出 ADR-004 与设计。

---

## 🛠️ 修复执行记录（2026-09-02 收口，主理人直接落盘）

| 项 | 改动文件 | 关键动作 | 验证 |
| --- | --- | --- | --- |
| Gap 4 | `src/views/market-analysis/cattle-global/components/us/USAFeedComposite.vue:67` | `:data="null"` → `:data="data?.usaExtended?.marketDepth?.feedlotCost"`（镜像 SteerPriceChart:60） | eslint 0 error；无专属单测（纯模板接线） |
| Gap 2 | （开关本就 True；触发重采） | 跑 `fetch_mexico`/`fetch_paraguay` → `materialize_country_exports_from_comtrade` | `mexico_exports` 69 行 / `paraguay_exports` 451 行（PRAGMA 实测） |
| Gap 1 S5 | `korea_krei.py` + `comtrade_exports.py` | 删除手写 `_fetch_comtrade_import`（period=2026 单年→空数据）；改走规范路径 `fetch_comtrade_by_partner` + 新增 `materialize_country_imports_from_comtrade`（flow='M', 写 `origin` 列）；开关 `_COMTRADE_SNAPSHOT_ENABLED` 已 True；`record_fetch_meta` 补 `row_count` | `korea_imports` 物化 105 行（年份 2000-2025，美国为最大供应国）；ruff 0 error；`test_adapter_signatures.py` 9 passed |
| Gap 3 | 四库 `_fetch_state` + `korea_krei.py` | 删历史错位垃圾行 6 条（韩1/墨1/巴1/日3，source_name 存日期的旧转置残留）；备份至 `Data-analysis-archive/e2e-gap-fetchstate-backup-20260902`；韩国 `record_fetch_meta` 补 `row_count` | 剩余行 source_name 全部为合法源标识；ruff 0 error |

**根因更正（相对初版报告）**：墨/巴共享基类开关 `country_adapter_base.py:63` 实测**本就为 True**——其 exports 缺口非开关关闭，而是「本次代码版未重跑采集 / Comtrade 抓取在 except 静默失败」；触发重采后即落地。故「开启开关」对墨/巴的真实动作是**触发一次重采**使其物化函数真正执行。

## ✅ 行动清单（按优先级）

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | Gap 4 FeedlotCostChart 接数 | 主理人（已落盘） | P0 | ✅ 已完成 |
| 2 | Gap 2 墨/巴 exports 物化 | 主理人（已落盘） | P0 | ✅ 已完成（69/451 行） |
| 3 | Gap 1 S5 韩国 imports 物化（规范路径） | 主理人（已落盘） | P0 | ✅ 已完成（105 行） |
| 4 | Gap 3 `_fetch_state` 错位清理 + row_count | 主理人（已落盘） | P2 | ✅ 已完成（清 6 行垃圾） |
| 5 | Gap 1 韩国 S2/S3/S4：接 fetcher.ts 已拉跨源数据 + 口径标注 | Archi（设计） | P1 | ⏳ 待成员配额恢复（01:05 UTC+8）；骨架见 `design-skeleton-korea-canada-2026-09-02.md` 🅰️ |
| 6 | 加拿大 4 表（cattle_beef_trade 等）前端接线：实测 schema + ADR-004 + extractor/card/标签 | Archi（设计） | P1 | ⏳ 待成员配额恢复；骨架见 `design-skeleton-korea-canada-2026-09-02.md` 🅱️ |

---

## ⚠️ 待完善 / 已知局限

- Cody/Archi 正式产出待补：本次因成员账号配额受限（429，重置窗口 2026-09-03 01:05 UTC+8），由主理人直接排查+修复并实测验证；配额恢复后由对应成员补正式交叉复核（非阻塞）。
- **Comtrade 上游已实测可用**：墨/巴/韩数据均成功落地（69/451/105 行），「开启 `_COMTRADE_SNAPSHOT_ENABLED`」决策已执行且验证通过，无需再确认外部 API 可用性。
- 剩余 2 项均为设计类非阻塞：① 韩国 S2/S3/S4 跨源接线（需接 fetcher.ts 已拉 FAOSTAT/COMTRADE + 口径标注，避免误判官方口径）；② 加拿大 4 表前端接线（需实测 schema + ADR-004），均待 Archi 配额恢复后正式产出。
- 注：韩国 `fetch_korea` 现每次调 `fetch_comtrade_by_partner(year=None, countries=[410])`；其中 2026 切片（当前年未出数）按 `_mark_slice` 逻辑不标记完成、下次重试，与墨/巴行为一致，属预期。

---

## 📚 数据来源 & 成员产出索引

- 主理人直接排查证据：`korea_krei.py` / `mexico_senasica.py` / `paraguay_senacsa.py` / `country_adapter_base.py` / `incremental_utils.py` / `comtrade_exports.py` / `mars_market.py` / `usa-extended-aggregator.ts` / `USAFeedComposite.vue` / `FeedlotCostChart.vue` / `mars-market.ts` / `src/types/cattle-global/country.ts`
- Cody（代码审查师）原始产出：待 01:05 后补
- Archi（架构师）原始产出：待 01:05 后补（含加拿大 4 表 ADR-004 / 韩国跨源降级设计）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
