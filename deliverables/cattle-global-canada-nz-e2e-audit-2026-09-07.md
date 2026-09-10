# Global Cattle · 加拿大 / 新西兰 tab 端到端检查

> 检查日期：2026-09-07 ｜ 范围：爬虫控制台 → 采集入库 → 前端读取方法：源码 + `data/cattle_global/cattle_canada.db`、`cattle_new_zealand.db` 实测

## 一、链路总览（三段）

```
① 爬虫控制台 CattleGlobalPanel.vue
      └─ DDD 模式卡片 source="canada" / "new_zealand"
② 采集器 + 适配器
      canada_collector → canada_adapter(StatCan) + canada_slaughter_adapter(AAFC) → cattle_canada.db
      new_zealand_collector → new_zealand_adapter(Stats NZ + NZ Meat Board) → cattle_new_zealand.db
③ 前端读取
      DashboardForTab → CountryDashboard → 各 section
      store.loadTabData → aggregateCountryData → fetchCountryTables(fetcher.ts) → extractor → 图表
```

- `source_catalog.py:80` 加拿大、`source_catalog.py:82` 新西兰均已注册、控制台可触发（✓ 两段①正常）。
- 前端无专属 `canada`/`new_zealand` 组件目录，全部走通用 `CountryDashboard` + 共享 section（`CountryUpstream/Midstream/Downstream/Trade`），国家差异由 `v-if countryId` 与 `extractors-*` 分支控制。

---

## 二、加拿大（canada）—— 逐段

### 阶段① 控制台

- `canada` 源注册、DDD 卡片可触发、enabled。✓

### 阶段② 入库（实测 `cattle_canada.db`）

采集器最近成功运行 **2026-09-03**。各表最新数据日期：

| 表                                 | 最新日期    | 评估                 |
| ---------------------------------- | ----------- | -------------------- |
| `cattle_inventory`                 | 2026        | ✓ 正常               |
| `cattle_supply_disp`               | 2026        | ✓ 正常               |
| `farm_prices`                      | 2026-06     | ✓ 轻微滞后（可接受） |
| `canada_federal_slaughter_weekly`  | 2026-08-22  | ✓ 正常               |
| `canada_federal_slaughter_monthly` | 2026-08     | ✓ 正常               |
| `cattle_beef_trade`                | **2024-10** | ⚠️ 滞后 ~23 个月     |
| `frozen_meat_stocks`               | **2024-10** | ⚠️ 滞后 ~23 个月     |
| `livestock_value_head`             | **2025**    | ⚠️ 滞后 ~9 个月      |
| `cattle_farm_meat_prod`            | **2025**    | ⚠️ 滞后 ~9 个月      |

- 采集器本身**正常运行**，上述陈旧是 StatCan 对应 cube 的发布滞后（非代码 bug）。其中 `cattle_beef_trade` / `frozen_meat_stocks` 上游基本停更，刷新不到新数据。
- 已移除：`cattle_supply_balance`（PID 32100020 维度错配，2026-09-03 DROP，备份 `cattle_canada.db.bak_20260903_drop_supply_balance`）。前端供需改用 `cattle_supply_disp`。
- 遗留只读表 `statcan_crop_acreage` / `statcan_seed_crush` / `statcan_hog_*` / `statcan_sheep_supply_disp`：无活跃采集器写入，数据停在 2025–2026。

### 阶段③ 前端读取 ⚠️ 发现 1 处不一致

- `fetcher.ts` 的 `SKIP_TABLES`（L70-74）**显式跳过** `statcan_crop_acreage` 与 `statcan_seed_crush`（注释称"非牛类遗留，前端不拉取"）。
- 但 `extractors-extended.ts`：
  - `extractCanadaCropAcreage`（L355）读取 `statcan_crop_acreage`
  - `extractCanadaSeedCrush`（L387）读取 `statcan_seed_crush`
- 二者被 `country-aggregator.ts:321-322` 调用，`CountryUpstreamSection.vue` 的「图4 饲料作物播种面积」「图5 油籽压榨」依赖它（`hasCropAcreage` / `hasSeedCrush`，L557/L561）。
- **结果**：表在库中有数据（4041 / 108 行），上游 section 也有渲染代码，但 `fetcher` 跳过这两张表 → 这两个图表**永久空白**。属前后端不一致（要么恢复拉取、要么删掉这两个图）。
- 其余 active 表（库存/供需/屠宰周月）extractor 正常。
- 设计性隐藏（非 bug）：`CountryDownstreamSection` 卡片4「基础分类价格多线」对 `canada` 隐藏（L24/L198）。

---

## 三、新西兰（new_zealand）—— 逐段

### 阶段① 控制台

- `new_zealand` 源注册、enabled。✓

### 阶段② 入库 ⛔ 发现核心故障

`new_zealand_collector` 两个子源：

**A. Stats NZ 存栏（`nz_livestock`，AGR_AGR_003）—— 已失效**

- 依赖 `STATS_NZ_API_KEY`（`config.py:67` → `get_api_key("new_zealand")`）。
- **已验证：当前 env 与 `.env` / `.env.local` 均未配置该 key**（进程 env=False，文件 NONE）。
- `new_zealand_adapter.py:84-88`：key 缺失时 `fetch_new_zealand` 直接 `return {inserted:0, skipped:0, errors:0}`，仅打 warning。
- collector 合并 NZ Meat Board 的插入后 `total_inserted>0` → `evaluate_fetch_success`（base_collector.py:84 规则3）判 **SUCCESS**。
- **后果**：控制台显示"成功"，但 `nz_livestock` 一行未更新。该表冻结在 19626 行、最新 "As at June 30 2025"，且今后**永远无法刷新**，除非配置 key。属于**静默数据冻结**。

**B. NZ Meat Board 周度屠宰（`nz_weekly_slaughter`）—— 正常**

- 无需 key，公开 CSV。最新 `2025-2026` 季第 45 周（约 2026-08），滞后 3–4 周（上游天然滞后）。✓
- 注意：period-id 存在空洞（部分 id HTTP 500），靠递减探测兜底（`_NZMB_MAX_CONSECUTIVE_GAPS=12`）。

其他：

- 无 `new_zealand_router.py`（仅 `canada_router.py`）。不影响读取（走通用 `/data/new_zealand/{table}`），但与加拿大不对称。
- `nz_livestock` 本身是**年度**数据（"As at June 30"），即便修好 key 也只到 "As at June 30 2026"（下次发布约 2026-10/11），天然滞后 ~15 个月。

### 阶段③ 前端读取

- `nz_livestock` / `nz_weekly_slaughter` 均正常拉取（不在 `SKIP_TABLES`）。
- `extractNzSlaughterByType` / `extractNzSlaughterByTypeAndArea` 读 `nz_weekly_slaughter`（✓）；`extractInventory` 读 `nz_livestock`（年度、陈旧）。
- **价格字段本就无数据源**：
  - `CountryUpstreamSection.vue:11` `hasPriceTrend && countryId !== 'new_zealand'` → 新西兰不渲染价格趋势。
  - `country-aggregator.ts:266` 把 `price.prices` 置 `null`。
  - → 新西兰 **Price 区块无 series 可显示**（系统无对应价格采集源）。
- 设计性隐藏：`CountryUpstreamSection` 对新西兰显示 `no-plan`（L242/L247，无生产计划图）；`CountryDownstreamSection` 卡片4 对 `new_zealand` 隐藏（L25/L199）。

---

## 四、汇总：哪些数据源 / 字段无法更新

| 国家 | 数据源 / 字段 | 阶段 | 状态 | 根因 |
| --- | --- | --- | --- | --- |
| 加拿大 | `statcan_crop_acreage`（图4 饲料播种面积） | ③前端 | ⛔ 永久空白 | `fetcher.ts` SKIP_TABLES 跳过，但 extractor 仍引用 → 数据在库却不拉取 |
| 加拿大 | `statcan_seed_crush`（图5 油籽压榨） | ③前端 | ⛔ 永久空白 | 同上 |
| 加拿大 | `cattle_beef_trade` | ②入库 | ⚠️ 陈旧 2024-10 | StatCan cube 上游停更 |
| 加拿大 | `frozen_meat_stocks` | ②入库 | ⚠️ 陈旧 2024-10 | StatCan cube 上游停更 |
| 加拿大 | `livestock_value_head` | ②入库 | ⚠️ 陈旧 2025 | StatCan 发布滞后 |
| 加拿大 | `cattle_farm_meat_prod` | ②入库 | ⚠️ 陈旧 2025 | StatCan 发布滞后 |
| 新西兰 | `nz_livestock`（存栏） | ②入库 | ⛔ 冻结 | `STATS_NZ_API_KEY` 未配置 → 静默 0 行，控制台仍显示成功 |
| 新西兰 | 价格区块（Price series） | ③前端 | ⛔ 无数据 | 系统无新西兰价格采集源（设计性缺失） |
| 新西兰 | `nz_weekly_slaughter`（周度屠宰） | ②入库 | ✓ 正常（滞后 3–4 周） | 上游天然滞后 |

---

## 五、修复建议

1. **【关键】配置 `STATS_NZ_API_KEY`**：申请 https://portal.apis.stats.govt.nz 后写入 `.env.local`（`STATS_NZ_API_KEY=...`）。否则新西兰存栏永久冻结。
2. **【关键】Stats NZ key 缺失应显式报错**：`new_zealand_adapter.py:84-88` 在 key 缺失时改为 `raise RuntimeError` 或返回 `errors=1`，避免被 `evaluate_fetch_success` 判成 SUCCESS 而静默冻结。
3. **【不一致】加拿大图4/图5**：二选一 —— 从 `fetcher.ts` SKIP_TABLES 移除 `statcan_crop_acreage` / `statcan_seed_crush`（恢复拉取，数据在库且较新），**或** 删除 `CountryUpstreamSection` 的图4/图5 及相关 extractor。当前状态是"有渲染代码、无数据"。
4. **【数据治理】加拿大陈旧表**：确认 `cattle_beef_trade` / `frozen_meat_stocks` 的 StatCan cube 是否仍发布；若停更则在前端标注"数据陈旧/停更"，避免误导。
5. **【小对称】** 新西兰缺 `new_zealand_router.py` 不影响功能，但与加拿大不对称，可补可不动。
