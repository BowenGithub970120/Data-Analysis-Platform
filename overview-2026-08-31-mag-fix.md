# 概览：阿根廷 MAG 数据闭环 + 一键更新整合（2026-08-31）

## 已完成

1. **mag_movimientos schema 漂移修复**（commit `467c393`）
   - 根因：`_ensure_table_dynamic` 调用处只传 `rows[0]` 作样本，列 `total` 仅出现在后续行 → 建表漏列 → INSERT 报 `no column named total`。
   - 修复：新增 `_union_sample(rows)`（所有行列键并集）替代 `rows[0]`；库内已守卫式 `ALTER ADD COLUMN total`；端到端验证 `target_date="31/08/2026"` → `{inserted:50, skipped:9, errors:0}`，0 错误。
   - 新增回归测试 `test_argentina_mag_schema_drift.py`（4 passed，纯内存 sqlite）。

2. **freshness 日期归一化守卫修复**（同 commit）
   - 根因：`_detect_date_column` 把 `period_norm`(月级) 排于 `date`(日级) 之前，掩盖 IPCVA 真实停更日(2023-10) 误显为 2026-03。
   - 修复：日期列优先级 日级列 > `period_norm`(月级兜底) > 文本周期列 > 年份列；`ipcva_precios_gancho/pie` 入 `WHITELIST_TABLES`（真实停更 2023-10，降级 WHITELISTED）；`magyp_cattle_*` 改 `monthly_slow`。
   - 实跑：阿根廷 CRIT 5→4，无回归。

3. **阿根廷两价格表回溯补抓**（此前完成，库已自愈）：`backfill_mag.py` 后台 `WsWNLd` 回填 8-22~8-31，DB 已备份至 `archive/argentina-mag-backfill-2026-08-31/`。

## 关于"把修复组做到一键更新 + 只保留最新方法"

- **一键更新（DDD fetch_all）增量路径本就用 `_incremental_column`(默认 date)，不受 period_norm 优先级 bug 影响**；该 bug 仅存于监控脚本 `freshness_scan`，已修复且控制台新鲜度判定复用之。→ 一键更新保持干净，缺口回溯(backfill)保持独立，二者正交不混。
- **"只保留最新方法"** = 删除一次性临时脚本（`backfill_mag.py`/`run_fs_ar.py`/`verify_mov*.py` 已 rm，archive 留备份）；codebase 内标"已废弃"的适配器（magyp / ipcva 旧版 / cepea v1 / secex 旧格式）实为 `skip_auto_fetch` 冻结开关保护的冻结源（ADR-002），非可随手删的死代码，保留为最新规范方法。

## 验证

- 新回归测试 4 passed + 针对性 ruff 全绿。
- `test_base_collector` 组合运行挂起为**预存问题**（测 `base_collector.py`，本次未改、亦不 import 改动文件），与本次无关，以针对性测试替代。

## 提交

`467c393` — `fix(cattle): 修 mag_movimientos 列漂移与 freshness 日期归一化守卫`（3 文件，+122/-18）。
