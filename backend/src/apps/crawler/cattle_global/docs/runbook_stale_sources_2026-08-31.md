# cattle-global 陈旧数据源修复运维 Runbook（2026-08-31）

本文档记录三类"上游未失效但数据陈旧"修复的恢复操作：`faostat_trade`（解析上限）、`euro_milk_price`（上游停更）、`eurostat_agri`（切片 TTL）。

## 1. faostat_trade 恢复后重跑 SOP

**触发**：FAOSTAT 上游恢复可达（fenixservices 主 API 不再超时、bulks 不再 403）后执行。

**重跑命令**（独立入口，写入 `cattle_fao.db`）：

```python
from datetime import datetime
from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import settings
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
    run_faostat_trade_sync,
)

db_path = str(settings.DB_DIR_CATTLE_GLOBAL / "cattle_fao.db")
result = run_faostat_trade_sync(
    db_path,
    years=(1961, datetime.now().year),   # _YEAR_MAX 已改为 datetime.now().year
    force_download=True,
)
print(result)  # {'rows': N, 'skipped_no_m49': M}
```

**幂等说明**：内部 `sync_faostat_trade` 按主键 upsert，重复运行只更新不新增重复行；`force_download=True` 强制重拉压缩包但不破坏既有数据。

**成功校验**：返回 dict 须含 `rows`（本次幂等 upsert 行数，即 inserted 语义）与 `skipped_no_m49`（无 M49 映射跳过行，即 skipped 语义）；`rows > 0` 方视为成功。

**红线**：严禁对 `faostat_trade` 表执行 `DELETE` / `DROP` 整表——只增改不删。

**接线现状（orphaned）**：当前无任何调度调用 `run_faostat_trade_sync`（仅定义于 `faostat_adapter.py`，无 call site）。上游恢复后须**手动触发**本命令，或在 `fetch_all` / `FAOCollector` 中接入该入口纳入定时采集。

## 2. euro_milk_price 等 STALE_RECOVERABLE 表白名单自动过期

> ⚠️ **原"手动编辑 `freshness_scan.py` 删除 `WHITELIST_TABLES` 条目"步骤已废弃（Deprecated）。** 自 ADR-004 落地，`euro_milk_price` 等"上游停更/滞后可恢复"型表已改为扫描期**自动过期**，无需任何人工删行。

Eurostat `agr_r_milkpr` 上游出新数据（期 > 2024）后，扫描会**自动**将其从白名单摘除、回归 CRIT 监控。

### 机制如何工作

`WHITELIST_TABLES` 现支持结构化条目 `WhitelistEntry(kind, stagnation_ceiling, date_cols, ...)`（旧纯字符串值经 `_as_entry()` coerce 为 `kind=STATIC`，向后兼容）。当某条目 `kind=STALE_RECOVERABLE` 时，每次扫描观测本地库最新日期：若 `observed > stagnation_ceiling`，则**自动从生效白名单摘除、回归 CRIT 监控**（退出码 1，CI 告警），并把该次过期记录**写入账本文件**（不回改写 `.py` 源码，保持 git 跟踪与 code-review 审计链路）。

> 观测前提：采集管线会在上游恢复后把新数据拉进本地库（受 `eurostat_agri.py` 的 `_slice_done` 30 天 TTL 约束，采集与扫描周期差 ≤30 天）。扫描仅读本地库，**零网络调用**，不引入上游 API 故障面。fail-safe：观测失败（`max_date is None`/库不可读）、或 `observed <= stagnation_ceiling`、或账本解析异常——一律**保守保留**白名单，绝不误判为"已恢复"。

### 当前标记为 STALE_RECOVERABLE 的表与 ceiling

| 表 | stagnation_ceiling | 观测列 | 说明 |
| --- | --- | --- | --- |
| `europe.euro_milk_price` | `2024-12-31` | `year` / `month` | `period='2024M12'` 通用解析不到，按 year/month 双列补算观测日 |
| `agridata.agridata_raw_milk_prices` | `2026-07-31` | `end_date` | 正常解析 |
| `grace.grace_tws` | `2026-03-01` | `date` | 正常解析 |

### 如何验证已自动解除

满足以下任一，即视为该表已自动过期、回归监控：

1. **查账本**：`data/cattle_global/_whitelist_auto_expired.json` 的 `auto_expired` 数组中出现该 key（含 `kind` / `original_reason` / `stagnation_ceiling` / `observed_max_date` / `expired_at` / `scan_date`，可审计）。
2. **看扫描 summary**：stdout JSON 的 `auto_expired_whitelist` 字段列出本运行自动过期的 key。
3. **下次扫描回到 CRIT**：重跑扫描，该表状态由 `WHITELISTED` 变回 `CRIT`/`WARN`/`OK`。

```bash
python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan
# 期望 europe.euro_milk_price 状态由 WHITELISTED 变回 CRIT（上游已出 2025+ 数据）
# summary 中 "auto_expired_whitelist": ["europe.euro_milk_price"]
```

### 误过期回滚（--restore-whitelist）

若观测信号误判（如本地库脏数据导致 `observed > ceiling`），从账本移除指定表、恢复白名单：

```bash
python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan --restore-whitelist europe.euro_milk_price
# 输出 restored whitelist entry (re-added to WHITELISTED): europe.euro_milk_price
```

回滚后该表重新回到 `WHITELISTED`，下次扫描不再自动过期（除非再次观测到 `observed > ceiling`）。

## 3. eurostat_agri `_slice_done` 30 天 TTL 机制

`_slice_done(conn, source, dataset, slice_key, ttl_days=30)`（`eurostat_agri.py:430`）：切片完成且 **≤30 天** 视为有效并跳过；超过 30 天 TTL 即过期，允许重新抓取。

**设计理由**：Eurostat 数据常迟到修订或上游中断后补发；30 天窗口在"避免已完成切片被永久冻结（completed=1 永久阻塞）"与"防止频繁重抓"间取平衡，捕获迟到修订与上游恢复。符合项目既定 ADR「数据应始终可重新抓取」。

**先例一致**：`argentina_mag` 此前已取消 `completed` 永久阻塞开关，本改动与之对齐。

## 4. 已知残留风险

- **faostat_trade**：FAO 上游宕机期间 `freshness` 仍标 `CRIT`（数据待上游恢复 + 本 SOP 重跑），非采集故障。
- **australia / uk / pasture_soil_moisture**：上游发布滞后（自然补齐），随上游发布自动收敛，**无需人工动作**。
- **下列白名单条目仍需人工移除（kind ∈ STATIC / DESIGN_EMPTY / UNREACHABLE，不会自动过期）**：自动过期机制仅作用于 `STALE_RECOVERABLE`，以下条目若需解除，**仍须手动编辑 `freshness_scan.py` 的 `WHITELIST_TABLES` 删除对应行**：
  - `uruguay.inac_exportacion_mercados`（`design_empty`，`unavailable=True`）
  - `brazil.ipea_*`（2026-08-31 记为上游整站不可达；2026-09-04 复核已恢复可达 HTTP 200，DB 数据等于上游最新，系区域序列发布滞后而非停更；保留序列，复核后决定保留）
  - `brazil.ibge_slaughter_state`（州级 `trimestre` 文本列无法解析）
  - `argentina.ipcva_precios_gancho` / `ipcva_precios_pie`（见下）
- **ipcva 暂未纳入自动过期**：`ipcva_precios_gancho` / `ipcva_precios_pie` 的 date 列真实最新为 `2023-10`，但混入 2026 行，观测信号不可靠；为保守起见保持人工处理（STATIC），待上游修复/数据清洗后再评估是否转 `STALE_RECOVERABLE`。
