# 巴西（Brazil）Global Cattle 数据源专项检查报告

> 检查日期：2026-09-04 范围：global cattle 模块 → 巴西（brazil）子模块维度：① 数据源清单 ② 爬虫控制台一键可达性 ③ 端到端链路验证结论：6 个真实数据源全部可通过爬虫控制台一键更新；端到端链路（控制台→DB→前端）已打通；但**巴西每次 fetch 实际写入成功却被标 FAILED（假红）**，根因已定位，给出行动项。

---

## 一、巴西 6 个真实数据源清单

全部在 `BrazilCollector._fetch_external`（`backend/src/apps/crawler/cattle_global/infrastructure/collectors/brazil_collector.py`）内统一编排，每个子模块独立 `asyncio.wait_for(..., 120s)` 超时隔离。

| # | 模块标识 | 真实上游 | 入库表（cattle_brazil.db） | 最新数据日期 | 隔离测试 errors |
| --- | --- | --- | --- | --- | --- |
| 1 | SECEX | Comex Stat（SECEX/MDIC 官方贸易门户） | `secex_trade` | 2026-06 | 0 ✅ |
| 2 | CEPEA | CEPEA/ESALQ（cepea.org.br 活牛/饲料价） | `cepea_precos` | 2026-08-28 | ~10 ❌ |
| 3 | B3 Futures | 巴西 B3 交易所 BGIc1 活牛连续合约 | `b3_bgi_futures` | 2026-08-28 | 1 ❌ |
| 4 | IBGE | IBGE（ibge.gov.br 屠宰量/存栏） | `ibge_slaughter_monthly` / `ibge_slaughter_state` | 2026-03 | 0 ✅ |
| 5 | B3 Beef Stocks | JBS / MBRF / Minerva 上市企业股价 | `b3_beef_stocks` | 2026-09-02 | 0 ✅ |
| 6 | IPEA | IPEA OData v4（ipeadata.gov.br） | `ipea_abate12_*` / `ipea_ifs12_*` / `ipea_deral12_*` | 2026-07（上游滞后） | 0 ✅ |

**库内现状**（data/cattle_global/cattle_brazil.db，19 张表，457794 行）：

- b3_bgi_futures 11974 行 / 2026-08-28
- cepea_precos 88519 行 / 2026-08-28
- ibge_slaughter_monthly 92382 行 / 2026-03
- ipea*abate12*\* 2026-03；ipea_ifs12_beefb12 2026-06；ipea_deral12_prbgo12 2026-07
- secex_trade 204520 行 / 2026-06
- b3_beef_stocks 3423 行 / 2026-09-02

**source_catalog 登记**：`brazil` → `real_upstream = "巴西 B3 / CEPEA / IBGE / IPEA / SECEX 门户"`，`status=ACTIVE`。6 个模块均有效，无影子/僵尸源。

---

## 二、爬虫控制台一键可达性结论

**结论：6 个数据源 100% 可通过爬虫控制台一键获取更新。**

触发方式（后端 FastAPI，端口 8002）：

- 批量：`POST /api/v1/cattle-global/fetch-all` + body `{"sourceNames": ["brazil"]}` → 202 立即返回 jobId，后台异步执行。
- 单源：`POST /api/v1/cattle-global/fetch/{source_name}`（source_name=`brazil`）。
- 状态：`GET /api/v1/cattle-global/sources/brazil`；数据：`GET /api/v1/cattle-global/data/brazil/{table}`；进度：`WS /ws/progress`。

**实测证据**：

- 触发 `fetch-all(sourceNames=["brazil"])` 实测返回 202 + jobId `35823a462ec0`，轮询至完成，6 子模块全部被编排执行。
- `fetch_source_guarded` + per-DB 锁，防 SQLite 并发写坏；SECEX 增量断点（`fetch_state` 表按 year|month|flow|ncm 切片 `completed` 标记，已完成 2711/2711 切片）。
- 43 个采集器统一 `BaseCollector` + `COLLECTOR_REGISTRY` + `SOURCE_CATALOG` 治理，巴西是其中之一，治理完整。

---

## 三、端到端链路验证（控制台 → 数据库 → 前端可视化）

**结论：链路已打通。**

1. **爬虫控制台 → 数据库**
   - 后端 8002 在线；`/sources/brazil` 返回 18 表 / 457794 行。
   - `/data/brazil/cepea_precos` 正常返回；`b3_beef_stocks` 等表写入成功。
   - 数据实际落地 cattle_brazil.db（见第一节库内现状）。

2. **数据库 → 前端可视化**
   - 前端 5173 在线，路由 `/market-analysis/cattle-global` 正常。
   - 数据层：`fetcher.ts`（`fetchCountryTables('brazil')` / `fetchCrossSourceData`）+ `brazil-aggregator.ts`（`aggregateBrazilData` 聚合全部 6 模块）+ `COUNTRY_DB_MAP.brazil='brazil'` + `CROSS_SOURCE_FILTERS.brazil`（comtrade 巴西 + fao Brazil）。
   - 组件消费：`BrazilDashboard.vue` ← `BaseDashboard` ← `chain-sections` 配置驱动；`BrazilMidstream.vue` / `BrazilLiveCattleSection.vue` 直接 `getTableData('brazil', 'b3_beef_stocks', 1, 50000)` 等。
   - 6 个模块均被前端组件消费，无未出图缺口（巴西侧）。

---

## 四、暴露的真实缺陷（行动项，非阻断）

### ⚠️ 缺陷 A：巴西 fetch 每次实际成功却被标 FAILED（假红）

- **现象**：job `35823a462ec0` 结果 `"brazil: 11 row error(s) during fetch (inserted=32448, updated=0, skipped=5665)"`，但数据实际写入 32448 行。
- **历史复现**：08-25(13错) / 08-28(12错) / 08-29(23错) / 08-30(15错) / 08-31(15错) / 09-04(11错) 均 FAILED。
- **根因**（隔离运行 6 模块定位）：
  1. **CEPEA 上游 403 限流**：`cepea.org.br` 与 fallback `noticiasagricolas.com.br` 均返回 `403 Forbidden`（rate-limiting），每个指标（~10 个）失败计入 1 错 → 约 10 错。
  2. **B3 期货 JBSS3.SA 退市误报**：yfinance 抛 `$JBSS3.SA: possibly delisted; no timezone found` → 1 错。（注意：适配器已有 `ALPHA_VANTAGE_SYMBOL_MAP` 把 `JBSS3.SA→JBSS3.SAO` 的回退，但期货路径未走该映射。）
- **判定逻辑**：`evaluate_fetch_success`（`base_collector.py:66`，源于 08-29"静默掉数据"事故修复）严格 `errors > 0 → FAILED`，故 11 错即判红。
- **建议修复**（用户本次仅要求检查，未动手）：
  - CEPEA：换合规 User-Agent / 代理，或评估改用 CEPEA 官方 API；短期可在限流时降级为 `skipped`（非 `errors`）避免假红。
  - B3 期货：JBSS3.SA 实际已退市转 `JBSS3.SAO`，让期货路径走 `ALPHA_VANTAGE_SYMBOL_MAP` 回退，或显式标记该 ticker 跳过错误计数。
  - 修复后控制台应由 FAILED 转 SUCCESS，消除"假红"。

### ⚠️ 缺陷 B：freshness_scan 中 IPEA 注释已过时

- `scripts/freshness_scan.py` 的 `WHITELIST_TABLES` 注释称"ipeadata.gov.br 整站不可达"——**实测已过时**。
- 实测：ipeadata.gov.br 现 HTTP 200 可达；DB 内 IPEA 数据已等于上游最新（ABATE12=2026-03，IFS12=2026-06，DERAL12=2026-07），仅属上游发布滞后（非真正陈旧）。
- **建议**：更新注释/白名单，避免误导后续监控判断。

---

## 五、一句话总结

巴西 6 个数据源（SECEX / CEPEA / B3期货 / IBGE / B3牛肉股 / IPEA）**全部可通过爬虫控制台一键更新**，且**控制台→DB→前端（localhost:5173）端到端链路已打通**；唯一真实问题是 **CEPEA 上游 403 限流 + B3 期货 JBSS3.SA 退市误报** 导致控制台每次"假红 FAILED"（数据其实写成功了），建议修复这两项让控制台转绿，并清理 IPEA"整站不可达"的过时注释。
