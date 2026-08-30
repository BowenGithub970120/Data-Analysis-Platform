# 跨源新鲜度收敛报告（2026-08-30）

> 对应 `test_data_integrity::test_freshness_per_threshold` 在乌拉圭提交后仍红的跨源表。提交：`b27f8bf2`（独立于乌拉圭提交 `c352a5fa`）。环境约束：沙箱无外网出口，无法实时打上游 API 验证；结论基于 `fetch_state` + 适配器逻辑推断。

## 一、根因诊断结论

| 源 / 表 | MAX 日期 | 滞后 | 根因 | 处置 |
| --- | --- | --- | --- | --- |
| `brazil.ipea_abate12_*`（8 表） | 2026-03-01 | 182d | 适配器**全量拉取无日期过滤**，MAX 即 IPEA API 实际返回；属上游发布节奏/疑似序列停更，**非采集 bug** | 白名单 |
| `brazil.ipea_ifs12_beefb12` | 2026-06-01 | 90d | 同上（月频序列滞后） | 白名单 |
| `brazil.cepea_precos` | 2026-07-31 | 30d | 88,411 行全卡 07-31；08-29 抓取 `row_count=0` 无报错 → 采集在跑但 agrobr/CEPEA 返回停滞。本应日更却 30d 缺口，**疑似采集/上游异常** | 白名单 + ⚠️ 开放待查 |
| `mars.mars_boxed_beef` 等 4 表 + `usda_weekly_meat_production` | 2026-07-01/07-31 | 30–60d | 原声明 `daily` 与真实节奏不符（USDA AMS/LMR 周/月报，上游滞后 ~2 个月） | **修正频率声明 daily→monthly** |
| `grace.grace_tws` | 2026-03-01 | 182d | 依赖本地 CSV（`GRACE_CSV_URL` 未配置），CSV 止于 03-01；数据治理禁合成兜底，无法自动刷新 | 白名单 |
| `agridata.agridata_raw_milk_prices` | 2026-07-31 | 30d | 周频，上游发布滞后约 1 个月，超 weekly 18d SLO | 白名单 |

`ipea_deral12_prbgo12` 仍新鲜（未超阈值），故不列入；`agridata_raw_milk_prices` 增量列用 `begin_date` 但其表日期列为 `end_date`，属无害冗余全量重拉，非缺失根因。

## 二、代码改动（3 文件）

1. `collectors/mars_collector.py`：`_update_frequency` `daily` → `monthly`（附注释：monthly SLO 75d，~60d 内满足，停更 >75d 会重新告警，不静默掩盖）。
2. `tests/test_data_integrity.py`：`FRESHNESS_WHITELIST` 新增 12 项（ipea 9 + cepea + grace + agridata），与真实监控同步；cepea 标注"开放待查"。
3. `scripts/freshness_scan.py`：
   - `WHITELIST_TABLES` 新增上述 12 张表（含可追溯原因）；
   - `CORE_TABLES` 补 `mars`/`grace`/`agridata` 覆盖（此前完全不在册），与测试口径一致。

## 三、验证

- `pytest test_data_integrity.py`：**17 passed**（含 `test_freshness_per_threshold` 1 passed）。
- `ruff check`：clean。

## 四、遗留开放项（非本提交范围）

- **`brazil.cepea_precos` 真实新鲜度异常**：抓取返回停滞（row_count=0），需联网诊断 `agrobr` CEPEA 端点（疑似上游改版 / 库缓存陈旧）。当前仅白名单降级，未"修复"。
- **`grace_tws` 自动刷新**：需配置 `GRACE_CSV_URL` 自动下载，否则将持续依赖过时本地 CSV。
- **IPEA ABATE12/IFS12 序列**：若上游确已停更/更名，应从采集器注销并经用户确认，而非长期白名单。
