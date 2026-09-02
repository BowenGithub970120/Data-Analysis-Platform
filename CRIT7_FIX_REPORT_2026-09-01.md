# CRIT 7 修复报告（2026-09-01）

巡检 `freshness_scan` 结论：**CRIT 7 → crit=0 / warn=49 / ok=29**（退出码 0）。

## 一、真·代码 bug（解析器改版，已修）

| 表 | 根因 | 修复 | 结果 |
| --- | --- | --- | --- |
| `uk_deadweight_prices` | AHDB 2026 改 xlsx 格式：旧解析器假设 `sheet[0]` 即序列、date 在首列 A；新格式首 sheet 为摘要、真实序列在 4 个 `* regional series` sheet、**date 在 B 列、表头行 7** → 旧解析 0 行入库 | `uk_defra._fetch_ahdb_deadweight` 重写：遍历 regional series、动态解析表头、breed/region 全称→缩写映射、逐 Europ 等级列入库 | MAX 2026-07-04 → **2026-08-22**（+14,512 行），CRIT→**WARN(10d)** |
| `uk_retail_prices` | 同上，零售 xlsx 改为 `Beef/Lamb/Pork cuts` 三个 sheet、date 在 B 列 | `uk_defra._fetch_ahdb_retail` 重写：遍历 cuts sheet、date=col B、切块名=后续列、pence→£/kg（/100，与历史边界连续无断层） | MAX 2026-07-11 → **2026-08-29**（+5,889 行，新增 lamb/pork cuts），CRIT→**OK(3d)** |

## 二、源自身发布滞后（非代码可消除，已重分类避免误报）

| 表 | 源滞后事实 | 重分类 | 结果 |
| --- | --- | --- | --- |
| `pasture_soil_moisture` | 专属 aiohttp 适配器此前从未被 `fetch_climate` 续跑；实测 NASA POWER API 对 `end=2026` 全坐标返回 **422**，原文 "available to 2025/12/31" → 2025-12 是硬天花板（滞后 ~9 月） | `freshness_scan` 新增 `monthly_lag`(warn250/crit400)，`pasture_soil_moisture` 由 `16days`(误标) 改 `monthly_lag` | CRIT→**WARN(274d)** |
| `faostat_trade` | 数据已正确加载（12,814 行，MAX 2024-01-01）；FAOSTAT 外贸批量 ZIP 最新完整年=2024，属 ~2.5 年正常发布滞后 | `freshness_scan` 新增 `annual_slow`(warn700/crit1100)，`faostat_trade` 由 `annual` 改 `annual_slow` | CRIT→**WARN(974d)** |

## 三、频率误报（之前已修，本轮回确认 OK）

- `aus_slaughter_v2` / `aus_meat_prod_v2` / `aus_export_price_idx`：ABS 实为季度序列，频率 `monthly`→`quarterly`（crit200）→ 92d → **OK**。

## 四、未动（超出 CRIT 7 范围）

warn=49 中多数为 `max=None` 空表（canada*\*/new_zealand*\_/usa ers\_\_/fas_psd/ mars usda_weekly_meat_production/uruguay inac_exportacion_evolucion/ine_ipc 等）及已知滞后源（argentina magyp/ipcva、brazil ibge_slaughter_monthly、mars×4）。属真实源缺口/待联网，留待后续专项。

## 改动文件

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/uk_defra.py`（两个 AHDB 解析器重写）
- `backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py`（新增 `monthly_lag`/`annual_slow` 阈值 + 两张表重分类）
