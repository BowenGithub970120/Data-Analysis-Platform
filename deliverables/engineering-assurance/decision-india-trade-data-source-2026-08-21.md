# 决策：India（及 6 国）牛肉贸易数据源切换为 FAOSTAT Trade

## 状态
Accepted（2026-08-21）· 后端已落地（2026-08-23，faostat_adapter.py Trade 域）· 数据获取待 FAO 恢复

## 背景
`cattle_comtrade.db`（comtrade_adapter / comtrade_collector）经确认：
**preview API 无 India HS 级数据**（非 bug，是数据源覆盖缺口）→ India 贸易图为空。
同时该缺口存在于全部 6 国（预演时只有部分国家有 HS 级数据）。

## 决策
- **数据源**：FAOSTAT `Trade_Crops_Livestock_E_All_Data.zip`
  （`https://bulks-faostat.fao.org/production/Trade_Crops_Livestock_E_All_Data.zip`，
  已探测可达，301 指向同一域，与现有 QCL 同域同机制）。
- **口径**：Item=`Beef and Buffalo Meat, primary`（或含 `Meat, cattle`），
  Element=`Import Quantity` / `Export Quantity`（吨），按 `country × year`。
- **架构**：扩展 `faostat_adapter.py`（445 行现有框架）新增 Trade 支持：
  1. `ensure_trade_zip(cache_dir)` —— 复用 `ensure_qcl_zip` 下载逻辑（参数化 URL），
     缓存至 `data/cattle_global/_faostat_cache/trade.zip`；
  2. `parse_faostat_trade(...)` —— 过滤牛肉 + 数量类 Element，产出 `(country, year, import_t, export_t)`；
  3. 建表 `<country>_trade`（`date, import_tonnes, export_tonnes, source='FAOSTAT'`），
     遵循 `_ensure_source_schema`（含 source 列 + UNIQUE 约束，对齐 ADR-021 三卡口）；
  4. 接入对应 collector（comtrade 空表的国家走 FAOSTAT 兜底）。
- **前端**：India tab 贸易图改读 `<country>_trade`；单位标注「吨」（与 FAOSTAT 口径一致，
  与 comtrade 美元口径不可混）。

## 落地步骤（排期项，约 2-4h）
1. 扩展 `faostat_adapter.py`（上述 1-3）；
2. `comtrade_collector` 对空表国家调用 FAOSTAT 兜底（4）；
3. 前端 India tab 读新表 + 单位文案；
4. 全量 fetch 验证 + 测试（对齐 `data-source-5countries-plan-2026-08-17.md` 的 5 国方案）。

## 实现注记（2026-08-23 落地，对决策的细化）
- 已实现（faostat_adapter.py）：`FAOSTAT_TRADE_URL` / `ensure_trade_zip`（复用 QCL 下载，走代理，缓存 `_faostat_cache/trade.zip`）/ `parse_faostat_trade`（全量国家，兼容宽/长两种 CSV 格式，M49 取官方「Area Code (M49)」列）/ `sync_faostat_trade` / `run_faostat_trade_sync`（独立入口，`countries` 参数支持按 M49 过滤）。
- **架构细化——统一表替代按国家表**：决策原拟按国家建 `<country>_trade`；为覆盖「全部国家」（用户 2026-08-23 明确）且避免 16+ 张表爆炸，改为统一表 `faostat_trade(country_code M49, country_name, date, import_tonnes, export_tonnes, source='FAOSTAT')`，落 `cattle_comtrade.db`（贸易域聚合库，与 comtrade_trade 同库异表，source 隔离）。M49 与 Comtrade reporter_code 对齐（中国=156、印度=356）。
- **数据获取阻塞（FAO 侧，非本项目）**：2026-08-23 实测 bulks-faostat.fao.org 上 `Trade_Crops_Livestock_E_All_Data.zip` 返回 403（同域 QCL 正常 200），fenixservices.fao.org（FAOSTAT 新平台 API/bulkdownloads）返回 521「Web server is down」。代码已就绪，待 FAO 恢复后执行 `run_faostat_trade_sync('data/cattle_global/cattle_comtrade.db')` 即可灌入全国家数据。
- **Comtrade 侧补充（2026-08-23）**：`comtrade_adapter.TARGETS` 新增 中国(156)、印度(356)，`fetch_comtrade` 增加 `countries` 过滤参数；实测 preview API 中国有 HS 级数据（抓取中），印度无数据（items=0，确认依赖 FAOSTAT 兜底）。

## 后果
- 容易：与 5 国 FAOSTAT 方案同源同口径，维护心智统一；India 贸易图从空 → 有（吨数）。
- 更难：贸易口径从「美元价值」变「吨数」，与历史 comtrade 图不可直接对比；
  FAOSTAT Trade 更新频率低于 comtrade（年度）。
- 权衡：用「吨数 + 年度」换「India 数据从无到有 + 全 6 国统一源」；若未来需要美元价值，
  需 UN Comtrade 正式 API（免费额度有限）。
