# Global Cattle「一键获取数据」未通排查（2026-08-28）

> 范围：前端采集控制台 `CattleGlobalPanel` 的「开始采集」按钮 → 后端 `/api/v1/cattle-global/fetch/{source}`（DDD）。结论：**50 个可点卡片中，5 个硬未通（路由/源不存在，点击必 500），4 个软未通（源存在但采不到真实数据/被跳过）。**

---

## 一、调用链路（已核对）

```
前端卡片 key
  → SCRIPT_KEY_TO_SOURCE[key]  →  source 名
  → startCattleGlobalScript(key)  →  startCGDDDFetch(source)
  → POST /api/v1/cattle-global/fetch/{source}        // cattle-global-ddd.ts:53,110-116
  → 后端 services.fetch_source(source)
       → _resolve_source_name (别名表)               // services.py:63-65
       → _source_repo.get_by_name  → 无则抛 "Unknown data source"
       → COLLECTOR_REGISTRY.get(source) → 无则抛 "No collector registered"
```

后端真正能 `/fetch/{source}` 的源 = `COLLECTOR_REGISTRY`（`infrastructure/collectors/__init__.py:86-130`，**41 个 key**）。

---

## 二、🔴 硬未通：5 个（点击必失败）

| 前端卡片 | SCRIPT_KEY_TO_SOURCE 映射 | 实际请求 | 后端结果 |
| --- | --- | --- | --- |
| `scfi` | `'shipping'` | `POST /fetch/shipping` | `COLLECTOR_REGISTRY` 无 `shipping` → **"Unknown data source" / "No collector registered"** |
| `ccfi` | `'shipping'` | 同上 | 同上 |
| `cicfi` | `'shipping'` | 同上 | 同上 |
| `bdi` | `'shipping'` | 同上 | 同上 |
| `bdti` | `'shipping'` | 同上 | 同上 |

**根因：**

1. 前端 `cattle-global-scripts.ts:77-81` 把 5 个海运卡片都映射到 `'shipping'`，但 `shipping` **不在** cattle-global 的 `COLLECTOR_REGISTRY`（海运是独立模块）。
2. 海运采集真实路由是 **`POST /api/v1/cattle-global/shipping/crawl/{source}`**（`shipping/api/router.py:212`），由 shipping 模块自己的 6-collector registry（`shipping/infrastructure/collectors`）支撑。前端 `startCGDDDFetch` 走的是 cattle-global 的 `/fetch/{source}`，**根本没调 shipping 模块的正确路由**。
3. 连带影响：`fetch-all`（run_all/acquire_all）遍历 cattle-global 的 `ALL_SOURCES`（无 shipping），**全量采集也抓不到海运数据**。海运数据目前只能靠 Excel 上传（`/shipping/excel` 的 `init_shipping_data`）或手动调 `/shipping/crawl/{source}`。

→ 采集控制台对海运运价**完全无法一键触发采集**。

---

## 三、🟡 软未通 / 预期跳过：4 个（源在，但采不到真实数据）

| 卡片 | 后端状态 | 行为 | 是否算 bug |
| --- | --- | --- | --- |
| `korea` | `SKIPPED`（source_catalog.py:107-112，用户 2026-08-27 决策主动跳过 KOSIS/KREI，不臆造） | `/fetch/korea` 被 collector 识别后跳过，不写库 | **预期内，非 bug** |
| `imf_weo` | `STALE`（缺 2026 版，待重采） | 采集可能部分失败/无新数据 | 上游延迟，需重采 |
| `gee_ndvi` | 源可用但**采集通道待重建**（collectors/**init**.py:127 注释；`gee_ndvi_router` 已被 router.py:206 注释掉） | 单源 `/fetch/gee_ndvi` 走 collector，但 GEE 通道未恢复，可能失败/空 | 通道待重建 |
| `grace` | `STALE`（GRACE JPL 发布滞后 2-3 月，库最新 2026-03） | `/fetch/grace` 走 collector，真实 CSV 可能缺失→失败 | 上游延迟；`grace_router` 已被 router.py:209 注释 |

> 注：OECD 已在本日早间整改中彻底退役并清除前端死引用（commit `5b4cf6ea`），控制台已无 `oecd` 卡片。

---

## 四、其他已核对（通，仅提示）

- `japan` 卡片：映射到 `'japan'` → 后端别名 `_SOURCE_NAME_ALIAS['japan']='japan_estat'`（`services.py:52`）→ **实际通**，但与 `japan_estat` 卡片**功能重复**（冗余，建议合并或隐藏其一）。
- `usda_psd` 卡片：走独立 `triggerUsdaPsdPull` 路径（非 /fetch），**通**。
- 其余 40 个卡片（europe/canada/comtrade/australia/…/mexico/paraguay/south_africa/fas_gats 等）映射 source 均在 `COLLECTOR_REGISTRY`，**可正常触发**。三国 exports 直连 Comtrade 物化表已验证可用。

---

## 五、修复建议（待确认）

**P0（5 个海运卡，硬未通）：** 二选一

- A. 前端 `SCRIPT_KEY_TO_SOURCE` 中 `scfi/ccfi/cicfi/bdi/bdti` 改为各自调用 `/api/v1/cattle-global/shipping/crawl/{key}`（新增 DDD 函数 `startShippingCrawl`），删除 `'shipping'` 这个错误中间源；
- B. 后端在 cattle-global `fetch_source` 增加 `shipping` 别名 → 转派 shipping 模块的采集器。
- 推荐 A（前端显式指向真实路由，消除"中间源"歧义）。

**P1（4 个软未通）：**

- `gee_ndvi`/`grace`：重建采集通道或明确在控制台标注"通道待恢复"（当前卡片 `disabled:false` 误导用户以为可采）。
- `imf_weo`：补 2026 版数据或标注 STALE。
- `korea`：保持 SKIPPED，建议在卡片上加"已跳过"角标而非普通可点态。

**P2（冗余）：** `japan` 与 `japan_estat` 合并去重。

---

_证据文件：src/api/system/cattle-global-scripts.ts、src/api/system/cattle-global-ddd.ts、backend/.../domain/services.py、backend/.../infrastructure/collectors/**init**.py、backend/.../infrastructure/source_catalog.py、backend/.../api/router.py、backend/.../shipping/api/router.py_
