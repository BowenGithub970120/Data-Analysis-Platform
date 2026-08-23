# 决策：India（及 6 国）牛肉贸易数据源切换为 FAOSTAT Trade

## 状态
Accepted（2026-08-21）· 方案定稿 · 落地排期（代码未落）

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

## 后果
- 容易：与 5 国 FAOSTAT 方案同源同口径，维护心智统一；India 贸易图从空 → 有（吨数）。
- 更难：贸易口径从「美元价值」变「吨数」，与历史 comtrade 图不可直接对比；
  FAOSTAT Trade 更新频率低于 comtrade（年度）。
- 权衡：用「吨数 + 年度」换「India 数据从无到有 + 全 6 国统一源」；若未来需要美元价值，
  需 UN Comtrade 正式 API（免费额度有限）。
