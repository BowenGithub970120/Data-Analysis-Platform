# 巴西 global cattle 数据源逐项排查（2026-09-04）

针对「为何数据源一致无法更新、是否纳入一键更新」的 5 个条目，逐个查代码 + 库内实际数据 + 上游可用性。

## 结论速览

| 条目 | 在一键更新里？ | 库内实际最新 | 真·无法更新？ | 根因 | 处置 |
| --- | --- | --- | --- | --- | --- |
| IBGE 各州屠宰量 | ✅ 是 | **Q1 2026（=2026-03）** | ❌ 否，已最新 | 见下「字典序陷阱」；Q2 2026 上游 IBGE 未发 | 无需修 |
| B3 交易所（期货+牛肉股） | ✅ 是 | 期货 2026-09-03 / 牛肉股 2026-09-02 | ❌ 否，在更新 | 前端视图滞后 | 无需修 |
| CEPEA 犊牛 MS 体重 | ⚠️ 机制在，但**覆盖缺口** | 2026-07-31（6588 行遗留） | ✅ 是（新适配器不采集体重） | agrobr 无体重端点 | 已知缺口，已注明 |
| IPEA 各品类屠宰量（abate12） | ✅ 是 | 2026-03-01 | ❌ 否（上游滞后） | IPEA 区域序列发布滞后数月 | 无需修 |
| yfinance（B3 牛肉股） | ✅ 是（走回退） | 经 Alpha Vantage 回退正常 | ❌ 否 | 中国需代理；已靠 AV 兜底 | 无需修 |

> **关键纠偏**：5 个里 4 个其实都在正常更新，数据已是最新。「看起来没更新」主要是两个错觉叠加—— ① 控制台**假红 FAILED**（上一轮已修，但运行中的后端未重载旧码，见文末）；② IBGE「卡在 Q4 2025」是**诊断查询踩了字典序 MAX 陷阱**（详见 IBGE 节）。

---

## 1. IBGE 各州屠宰量 —— 已最新（Q1 2026）

- 采集器 `brazil_ibge.py` → `fetch_brazil_ibge`，在 `BrazilCollector` 一键更新链路内（✅ 纳入）。
- 增量逻辑：`/p/last 4`（始终取上游最新 4 个季度），无 bug。
- 上游 SIDRA t1092 实测最新可得 = **Q1 2026（202601）**，Q2 2026 尚未发布 → 属上游发布滞后。
- 库内核实（绕过字典序陷阱）：
  - `ibge_slaughter_state` 含 **7926 行 `1º trimestre 2026`**；`latest 3 = [3º2025, 4º2025, 1º2026]`。
  - `ibge_slaughter_monthly` 的 `MAX(period_norm)=2026-03`（= Q1 2026）。
- ⚠️ **字典序陷阱**：`trimestre` 展示列像 `"4º trimestre 2025"` / `"1º trimestre 2026"`，`MAX(trimestre)` 按字典序会误判 `4º>1º` 而显示「Q4 2025」。代码注释（L192）已预警并用 `period_norm` 做真逻辑；排查时勿再用展示列求 MAX。
- 结论：IBGE 各州屠宰量**已更新到上游最新季度（2026-03）**，不是卡住。

## 2. B3 交易所 —— 在更新

- `b3_bgi_futures`（期货 BGIc1）与 `b3_beef_stocks`（JBS/MBRF/Minerva）均在 `BrazilCollector` 内（✅ 纳入）。
- 库内：`b3_bgi_futures MAX(refdate)=2026-09-03`、`b3_beef_stocks MAX(date)=2026-09-02`，均为最新。
- 「数据未更新」为前端视图滞后，后端数据正常。

## 3. CEPEA 犊牛 MS 体重（Bezerro MS Peso）—— 真实覆盖缺口

- `cepea_precos` 表机制在一键更新内，但 `_CEPEA_PRODUCTS` 只列 `bezerro`（**价格**），**没有 `bezerro_peso`（体重）**。
- 实测 `agrobr.cepea.indicador('bezerro_peso')` → **0 行**（agrobr 无此端点；Notícias Agrícolas 产品清单也不含 bezerro 体重）。
- 库内 `Bezerro MS Peso` 6588 行至 **2026-07-31**，系**迁移前旧爬虫遗留**，新适配器不再采集 → 停更。
- 该体重序列在 CEPEA 仅发表于 Cloudflare 保护的系列页（403，无法程序化），当前架构无自动源。
- 已修正模块注释（`brazil_cepea.py` 覆盖矩阵）注明此缺口与遗留数据，避免误判。
- 处置：属**已知覆盖缺口**，非 bug；如需该指标须另接源（手工 XLS 或代理绕过 Cloudflare），当前不自动更新。

## 4. IPEA 各品类屠宰量（abate12\_\*）—— 上游滞后，非 bug

- `brazil_ipea.py` → `fetch_brazil_ipea`，全量拉取 + 按 `refdate` 增量跳过（✅ 纳入，逻辑正常）。
- 库内 8 个 abate12 系列均至 **2026-03-01**；`ipea_ifs12_beefb12=2026-06`、`ipea_deral12_prbgo12=2026-07`（不同系列滞后不同）。
- IPEA 区域屠宰序列固有数月发布滞后，2026-03 大概率为当前已发布最新；上游本次从本环境返回 502/连接失败（瞬时），无法二次确认，但采集器逻辑无碍，下次运行会自动补更晚值。
- 结论：非代码 bug，跑一次即追上。

## 5. yfinance（中国需代理）—— 已由 Alpha Vantage 回退兜底

- `b3_beef_stocks_adapter.py` 主源 yfinance；中国环境常需代理，yfinance 可能整体不可用。
- 实测：yfinance 对 `JBSS3.SA` 抛 `possibly delisted`，**正确回退 Alpha Vantage `JBSS3.SAO` 并取到 100 行**；`MBRF3.SA`/`BEEF3.SA` 走 yfinance 直出。
- 若 yfinance 在华完全被墙，3 个标的全部回退 AV（已验证 AV 有 key 且可用），不影响更新。
- 结论：yfinance 不可用已被架构吸收，无需额外修复；部署侧如需稳定可配置代理。

---

## 控制台「假红 FAILED」根因与修复状态

- 上一轮修复（CEPEA/B3 上游暂不可用 → `skipped` 而非 `errors`）已写入磁盘，并经子模块级实跑验证（`errors=0`、JBSS3.SA→AV 100 行）。
- **但运行中后端是关掉 `--reload` 启动的**（`start_simple.py` L28：`reload` 仅当 `APP_ENV=development`）。本次控制台 `fetch-all` 实测返回 `brazil: 11 row error(s) ... skipped=0`（旧码特征），证明后端仍跑旧码；该次运行**实际写入 32460 行**（数据在更新，仅状态旗标错）。
- 要使控制台转绿，需重启后端加载新码：
  ```bash
  # 在 backend/ 目录，先停掉现有 8002 进程，再：
  APP_ENV=development python backend/start_simple.py 8002
  # 或不带 development（reload 关，但本次会加载已修复的代码）：
  python backend/start_simple.py 8002
  ```
  （沙箱无宿主进程权限，无法代为 kill/重启，请在你的终端执行。）

## 本次改动

- `backend/.../adapters/brazil_cepea.py`：覆盖矩阵注明 Bezerro MS Peso 缺口与遗留数据（无死代码保留）。
- 临时诊断脚本（`_db_dates.py` / `_upstream_check.py` / `_ibge_test.py` / `_verify_fix.py` / `_console_test.py`）已清理。
