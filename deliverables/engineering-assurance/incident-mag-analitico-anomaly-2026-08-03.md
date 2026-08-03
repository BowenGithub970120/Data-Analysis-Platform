# 阿根廷 MAG 逐笔交易数据异常调查报告

**日期**：2026-08-03
**工作流**：数据异常调查（工作流 3 事故响应变体）
**参与成员**：Cody（代码审查师，后端采集逻辑复核）、Zhen（主理人，数据库核查与汇编）

---

## 📌 TL;DR（执行摘要）

- **2026-06-16 肉用幼牛（MEJ）并未骤升**：当天 MEJ 成交量 117 头，处于历史正常区间（历史日均 151 头，峰值 740 头）。用户所见"骤升"实为 **2026-07-25 的全局尖峰**被误读日期。
- **真实异常在 2026-07-25**：`mag_analitico_precios` 表当天**所有品类暴涨约 390~660 倍**（MEJ 58,191 头 / 6,888 笔，历史日均仅 150 头）。
- **非重复导入 bug**：去重机制（`row_hash` + `INSERT OR IGNORE`）健全，全表重复行极少，MEJ 当日重复率仅 4.3%。
- **根因**：MAG 网站 `haciinfo000224` 端点在 2026-07-25 返回了异常庞大的报表（疑似历史累积/汇总或日期过滤失效），采集器 `_inject_fecha` 用请求日期强制注入 `fecha`，导致本应分布在不同日期的逐笔记录全部错配到 2026-07-25。
- **附加数据质量缺陷**：空 `categoría` 行合计 4,806,010 头，占全表总成交量 **26.1%**，前端 `buildDailyVolumeSeries` 直接跳过（不影响"肉用幼牛"系列，但掩盖了数据完整性问题）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（数据需清洗，图表需容错） |
| 阻塞项数量 | 1（2026-07-25 异常数据污染图表） |
| 关键行动项 | 5 条 |
| 建议下一步 | 立即隔离/清洗 2026-07-25 异常批次，并给前端加单日数据合理性截断 |

---

## 事故时间线

| 日期 | 事件 |
|------|------|
| 2022-01-04 ~ 2026-07-24 | `mag_analitico_precios` 正常增量采集，MEJ 日均 151 头，峰值 740 头 |
| 2026-06-16 | MEJ 117 头（正常日，被用户误认为"骤升"点） |
| 2026-07-25 | **全品类异常暴涨**：所有品类成交量达历史日均的 390~660 倍 |
| 2026-07-31 14:20:15 | `fetch_state` 中 `mag_analitico_precios` 记录 `updated_at`（最近一次采集/刷新） |

## 影响范围

- **数据表**：`data/cattle_global/cattle_argentina.db` → `mag_analitico_precios`
- **受污染日期**：2026-07-25（单一孤立异常日；全表 715 个交易日中，MEJ 仅此一天 >1000 头）
- **前端图表**：`ArgentinaLiveCattleSection.vue` 的"逐笔日成交量（按品类）"图（堆积折线图）在 2026-07-25 出现巨大尖峰，扭曲全图比例
- **不影响**：空 `categoría` 行已被 `buildDailyVolumeSeries` 跳过，不进入任何系列；"逐笔加权均价"图按 (fecha, categoria) 分组，2026-07-25 的 MEJ 加权均价也会被异常大样本拉偏

## SEV 评级

**SEV-3（数据质量异常，非生产事故）**

- 不影响系统可用性、不阻断采集管道
- 仅影响图表展示准确性（单日尖峰使 Y 轴比例失衡，其余日期曲线被压缩）

## 根因（5 Why）

1. **Why1**：图表在 2026-07-25 出现巨大尖峰 →
2. **Why2**：当日 `mag_analitico_precios` 数据量异常大（所有品类 ~390x）→
3. **Why3**：MAG 网站 `haciinfo000224` 端点（逐笔交易明细）在 2026-07-25 返回的报表包含异常庞大的记录集（疑似历史累积/汇总数据，或端点日期过滤在该日失效）→
4. **Why4**：采集器 `_inject_fecha`（`argentina_mag.py:761-806`）用请求日期 `date_str`（=采集当天）为**所有解析行**强制注入 `fecha`，未校验单日数据量合理性，也未优先采用源 HTML 表格内的日期列 →
5. **Why5**：缺少单日数据量上限校验与源端异常兜底；`fecha` 注入策略（请求日期优先于源数据内日期）放大了错配——若源报表本含多日数据，会被全部归到采集当天。

### 代码证据（确凿）

- **去重机制健全**：`_insert_rows`（`argentina_mag.py:948-971`）用 `row_hash = md5(sorted(row.items()))` 作主键，`INSERT OR IGNORE`。全表重复行极少，2026-07-25 当日 6,888 笔 MEJ 重复率仅 4.3% → **排除重复导入 bug**。
- **增量机制**：`fetch_argentina_mag`（`argentina_mag.py:259-268`）非 full_refresh 时若 `fetch_state.completed=1` 直接 skip → 每个 slice 只采集一次，不会因重跑翻倍。
- **日期注入**：`_build_url_params`（`argentina_mag.py:356-358`）`txtFechaIni = txtFechaFin = today_str`；`_inject_fecha`（`:761`）优先用表格内 `fecha` 列，若无则回退到 `date_str`（请求日期）。
- **前端跳过空分类**：`buildDailyVolumeSeries`（`argentina-data.ts:720`）`if (!categoria) continue` → 空 `categoría` 行不计入"肉用幼牛"或任何系列。

## 行动项

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 隔离/清洗 2026-07-25 异常批次（DELETE WHERE fecha='2026-07-25' 或重新以 full_refresh 校正） | Cody / 数据工程师 | P0 | 本周 |
| 2 | 前端"逐笔日成交量"图增加单日成交量合理性截断/告警（如超过历史 99 分位则标红或提示） | 前端 | P1 | 下个迭代 |
| 3 | 清洗空 `categoría` 行（占 26.1%），或明确其业务含义后单独归类 | 数据工程师 | P1 | 下个迭代 |
| 4 | 采集器增加单日数据量上限校验（如单日行数 > N 倍历史均值则告警并跳过） | Cody | P2 | 排期 |
| 5 | `fecha` 注入优先采用源 HTML 表格内日期列，请求日期仅作兜底 | Cody | P2 | 排期 |

## 预防措施

- **采集侧**：在 `_insert_rows` 前增加单日数据量 sanity check（阈值可配置，如 `当日行数 > 历史日均 × 10` 则记录 error 并跳过该端点当日写入）。
- **解析侧**：`_parse_mag_html` 对 `haciinfo000224` 这类逐笔明细端点，应优先提取表格内每行自带日期列；若端点无日期列（确认是当日报表），才用请求日期，并加注释说明。
- **展示侧**：`buildDailyVolumeSeries` 增加 outlier 检测，对单系列单日值偏离历史均值 > K 倍的点做视觉降级（虚线/标注），避免单日尖峰压垮整图比例。
- **监控侧**：将 `mag_analitico_precios` 的每日写入行数纳入采集后校验告警。

---

## ⚠️ 待完善 / 已知局限

- 仅通过数据库特征（倍数、重复率、去重键）推断根因，**未实时抓取 2026-07-25 当天 MAG 网站 `haciinfo000224` 原始 HTML** 以 100% 确认源端报表形态（需人工或定时任务复核）。
- `fetch_state` 中 `mag_analitico_precios` 的 `slice=daily`（按天分片），与 adapter 当前代码 `slice_key="latest"` 不一致，说明存在历史/独立采集入口，本文未穷举所有写入路径（但去重键一致，不影响"非重复导入"结论）。
- 空 `categoría` 行的业务语义（是汇总行？还是解析失败？）尚未确认，清洗前需明确。

## 📚 数据来源 & 成员产出索引

- **数据库核查（主理人 Zhen）**：`data/cattle_global/cattle_argentina.db` → `mag_analitico_precios` 逐日聚合、品类倍数对比、空分类占比、row_hash 唯一性。
- **代码审查（Cody，代码审查师）**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py`（采集/解析/去重/日期注入逻辑）、`collectors/argentina_collector.py`（调度入口）；前端 `src/utils/cattle-global/argentina-data.ts:710-742`（`buildDailyVolumeSeries`）。
- **前端图表**：`src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiveCattleSection.vue:319-326`（"逐笔日成交量（按品类）"图）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（尤其 2026-07-25 数据是否清洗、采集器是否改造）请由人类工程负责人复核。
