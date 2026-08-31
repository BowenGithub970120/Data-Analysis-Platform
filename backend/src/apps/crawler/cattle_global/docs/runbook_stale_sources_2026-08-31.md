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

## 2. euro_milk_price 恢复后移除白名单

Eurostat `agr_r_milkpr` 上游出新数据（期 > 2024）后：

1. 编辑 `scripts/freshness_scan.py` 的 `WHITELIST_TABLES`，删除 `europe.euro_milk_price` 条目（含第 116–118 行注释与键）。
2. 重跑扫描确认其回到 `CRIT` 巡检：

```bash
python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan
# 期望 europe.euro_milk_price 状态由 WHITELISTED 变回 CRIT
```

## 3. eurostat_agri `_slice_done` 30 天 TTL 机制

`_slice_done(conn, source, dataset, slice_key, ttl_days=30)`（`eurostat_agri.py:430`）：切片完成且 **≤30 天** 视为有效并跳过；超过 30 天 TTL 即过期，允许重新抓取。

**设计理由**：Eurostat 数据常迟到修订或上游中断后补发；30 天窗口在"避免已完成切片被永久冻结（completed=1 永久阻塞）"与"防止频繁重抓"间取平衡，捕获迟到修订与上游恢复。符合项目既定 ADR「数据应始终可重新抓取」。

**先例一致**：`argentina_mag` 此前已取消 `completed` 永久阻塞开关，本改动与之对齐。

## 4. 已知残留风险

- **faostat_trade**：FAO 上游宕机期间 `freshness` 仍标 `CRIT`（数据待上游恢复 + 本 SOP 重跑），非采集故障。
- **australia / uk / pasture_soil_moisture**：上游发布滞后（自然补齐），随上游发布自动收敛，**无需人工动作**。
