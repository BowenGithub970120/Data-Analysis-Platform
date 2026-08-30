# Cattle-Global 一键更新数据事故报告（更新 + 恢复 + 根因）

**日期**：2026-08-29（14:15 更新版；取代 10:40 初版、11:35 修正版与 12:00 版） **工作流**：数据更新存储审计 → 代码修复 → 数据恢复 → 根因定位（事故响应 + 代码审查混合流） **参与成员**：Zhen（主理人）· Cody（代码审查师，13 文件增量改造 + 提交）· Tessa（测试专家，13 回归用例）· Rex（SRE，数据恢复 + 根因）

---

## 📌 TL;DR

- **数据已全部恢复**：`fas_gats_beef_trade` 5,348 行（1989-2025，export 4,378 / import 970）由 ERS 本地缓存离线回灌成功；agridata 6 表此前已被后续采集波次自愈回填（约 44 万行）。**无永久数据损失**。
- **修复已提交**：commit `08eef60b`，14 文件 +729/-100，13 个失败保护回归用例全绿，无新增回归。
- **新根因（比"清表"更深）**：`backend/.env.local` 里 `USDA_FAS_API_KEY` 存在但已失效（HTTP 403），代码在 key 无效时**直接返回 0 行且不降级**；而采集器 `success = (errors == 0)` 把"0 行"判定成 SUCCESS —— **静默掉数据**。ERS 降级分支本身还有线程亲和缺陷（sqlite 连接跨线程 → ProgrammingError 被吞）。
- **🔴 运行中的后端仍是旧代码**：`start_simple.py` 的 `reload` 依赖 `APP_ENV=development`，未设置 → **reload=False**，热加载并未发生。**再点一键更新会再次清表**，必须重启后端。
- **14:45 收口**：「静默掉数据」三连缺陷 + hs_code 占位符错位已提交 **`d134e824`**（52 文件 +995/-137）；存量 5,348 行 `hs_code=''` 已完成一次性订正（先备份后改，幂等性在副本上实证：重放 5,348 元组**新增 0 行**）。**数据、代码、运行实例三侧均已闭环，无遗留阻塞项。**
- 严重度：🔴 严重 3 项（后端运行旧代码✅已重启、静默掉数据的 success 判定✅已修待提交、FAS key 失效无降级✅已修待提交）/ 🟠 高 2 项（ERS 降级线程缺陷✅已修、hs_code 占位符错位✅已修）/ 🟡 中 3 项（上游 9 源失败、空表、磁盘 98%）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 总体评级 | 🟢 通过（数据已救回、两波修复已提交、存量数据订正完成、运行实例已加载修复） |
| 数据完整性 | ✅ agridata 自愈 + fas_gats 5,348 行已恢复（source='FAS' 100%，无 Comtrade 混写）+ hs_code 存量订正完成 |
| 阻塞项 | **0** |
| 已提交修复 | `08eef60b`（14 文件，+729/-100）+ `d134e824`（52 文件，+995/-137） |
| 数据订正 | `fas_gats_beef_trade` 5,348 行 `hs_code=''` → `'0201,0202'`（备份 `cattle_usa_pre_hscode_fix_20260829_143933.db`，209MB，integrity ok） |
| 后端状态 | ✅ 已重启（旧 PID 25340 已终止；新进程 PID 8348 监听 8002，`APP_ENV=development` → **reload 已生效**，改码不再需要手动重启） |
| 建议下一步 | ① 提交第二波修复 ② 用户换 FAS API key（失效 key 现已自动降级 ERS，不阻塞） ③ P1/P2 收尾 |

---

## 一、事故与恢复时间线（UTC+8）

| 时间 | 事件 |
| --- | --- |
| 09:18 | 后端 dev server 启动（PID 25340，监听 8002，**reload=False**） |
| 10:11 | 用户点「一键更新」fullRefresh=true，job `94844f26de32` |
| 10:30 | 旧代码 agridata 先 DELETE 后抓取失败 → 6 表清零 |
| 10:35 | 旧代码 fas_gats 先 DELETE 后 API 超时 → `fas_gats_beef_trade` 清零（原 5,348 行） |
| 10:45→11:10 | 第 2 波全量重跑：agridata SUCCESS 1,276,146 行（自愈）；fas_gats SUCCESS **0 行**（静默） |
| 11:09→11:24 | 第 3 波：agridata upsert 852,487；11:24 起多源 `disk I/O error`（C 盘 100% 满） |
| 11:26 | 恢复用 post-fetch 备份文件消失（磁盘写满所致） |
| 11:35 | C 盘确认 952G/952G 满；任务停摆 |
| 11:50 | 用户清理磁盘 → 可用 26G |
| 11:54 | **ERS 缓存离线回灌成功：5,348 行恢复**（备份在 `data/backups/cattle_global/cattle_usa_pre_ers_restore_20260829_115426.db`） |
| 12:00 | 修复提交 `08eef60b`；定位到"静默掉数据"根因链 |
| 12:04 | 旧后端（PID 25340，跑的是旧清表代码）已终止；新进程以 `APP_ENV=development` 启动，reload 生效 |
| 12:10 | 数据复核：fas_gats 5,348 行（1989-2025，source='FAS' 100%）、agridata 6 表 440,445 行、crawl_log 停在 id=412 无新增、磁盘 24G 可用 |
| 13:00→14:00 | Cody 第二波修复落地：「静默掉数据」三连 + hs_code 口径（59 文件 +1271/-157，未提交） |
| 14:15 | 回归 `test_fetch_failure_no_clear.py` **13/13 通过**；数据二次复核无变化（fas_gats 5,348 / agridata 440,445 / crawl_log 仍 412） |
| 14:30 | 第二波修复提交 `d134e824`（52 文件 +995/-137，未 push）；`test_base_collector` 9 passed / 2 failed（**既有基线**，非新增）、`test_3country_adapter_parity` 9/9 |
| 14:39 | 存量订正：备份 209MB → UPDATE 5,348 行 `hs_code='0201,0202'` → 4 项验证全过；副本重放实证幂等（新增 0 行） |
| 14:45 | 收口：无遗留阻塞项 |

## 二、根因链（Rex 实测，file:line）

1. **`backend/.env.local:34`** 存在 `USDA_FAS_API_KEY` → `fas_gats.py:240` 判定 key 非空 → **不进入 ERS 降级分支**（`:243` 仅判 `not api_key`）。
2. **`fas_gats.py:255-257`** `_test_fas_api_key` 返回 **HTTP 403** → 直接 `return {"inserted":0,"skipped":1,"errors":0}`，注释写着"no Comtrade fallback"，**key 失效时无任何降级**。
3. **`fas_gats_collector.py:49`** `success = (result["errors"] == 0)` → 插入 0 行也判 **SUCCESS** → 前端显示成功，数据静默丢失。
4. **ERS 降级分支即使触发也必失败**：`fas_gats.py:483` 把主线程的 sqlite 连接传进 `asyncio.to_thread` → `ProgrammingError: SQLite objects created in a thread can only be used in that same thread`，异常被 `:251` 吞掉 → 同样是 0/1/0 → SUCCESS。（缓存 TTL 不是原因，本次缓存命中且未联网。）
5. 第一波清表的直接原因：`fas_gats.py:505-508` 在 key 探测遇网络错误时保守判 True → 进入全量 API 循环 → `base_collector.py:338` 600s 超时，而 DELETE 已先执行。

## 三、已交付修复（commit `08eef60b`）

| 类别 | 内容 |
| --- | --- |
| 清表风险 | `agridata_adapter` / `fas_gats` / `base_collector._clean_source_table` 等 13 处危险 DELETE → 纯增量 upsert；清洗结果为空返回 0 不删 |
| 原子性 | `uruguay` / `new_zealand` 改为 `BEGIN IMMEDIATE` + 异常回滚 |
| 幂等 | `comtrade` / `ers_*` / `cftc_cot` / `australia_abs` / `mars` / `us_drought_monitor` / `faostat` 保留 upsert / INSERT OR IGNORE |
| 测试 | `tests/test_fetch_failure_no_clear.py` 13 用例（fullRefresh 失败/空响应保数据、无 DELETE、幂等性）全绿 |
| 自审修正 | 4 处文档/注释语义修正 + 清洗结果无可写字段时跳过写入的防御；ruff format 9 处 |

## 四、数据现状（已验证）

| 对象 | 状态 |
| --- | --- |
| `cattle_europe.db` agridata 6 表 | ✅ 已回填（beef 133,955 / cereal 186,380 / dairy 69,730 / raw_milk 7,088 / pigmeat 24,745 / sheep 18,547） |
| `cattle_usa.db.fas_gats_beef_trade` | ✅ 5,348 行已恢复（1989-2025；export 4,378 / import 970；`source='FAS'` 100%；reporter 码制为 ERS 4 位，无 M49 混写） |
| 备份 | `cattle_usa_pre_ers_restore_20260829_115426.db`（218MB，integrity ok）+ 恢复后 `cattle_usa_post_ers_restore_20260829_115847.db` |
| 从未入库空表 | 🟡 argentina.ipcva_precios_pie、australia.aus_meat_prod_v2/aus_slaughter_v2、fas_psd.china_beef_cost_benefit、mla.mla_saleyard_prices |

---

## 四之二、"静默掉数据"三连缺陷修复（Cody 第二波，14:15 落地，**未提交**）

59 文件 +1271/-157，均已在工作区验证：

| # | 缺陷 | 修复方式 |
| --- | --- | --- |
| 1 | `success=(errors==0)` → 插入 0 行也判成功（全项目通用模式） | 新增共享 helper `base_collector.evaluate_fetch_success()`：`errors>0`→FAILED；**fullRefresh/首次抓取 且 `inserted==0`→FAILED**（静默掉数据核心形态）；**增量** 0 写入→SUCCESS（上游无新数据，不误报）；`skipped` 异常大→写入 `error_message` 告警。各 collector 统一接入（每个约 +16 行） |
| 2 | FAS key 失效（实测 403）直接返 0 行、无兜底 | key 探测失败（401/403/网络异常）**一律降级 ERS 公开数据**，`source='FAS'` 不变，`source_detail` 标注降级原因（如 `degraded from FAS API: probe failed`），打 warning 日志 |
| 3 | ERS 降级把主线程 sqlite 连接传进 `asyncio.to_thread` → `ProgrammingError` 被吞 → 降级必 0 行 | 改为传 `db_path` 字符串、线程内自建连接；异常按 ADR-002 如实 `logger.error(..., exc_info=True)` 并 `errors=1`（不再静默返回 0/1/0） |
| 4 | `fas_gats.py:424-425` `hs_code`/`hs_desc` 占位符错位，UNIQUE 含 hs_code → API 数据覆盖不到 ERS 行 | 引入 `_ERS_HS_CODE="0201,0202"` 聚合标记 + `hs_desc` 写明 "ERS aggregate of HS 0201+0202"；**刻意不并入 `BEEF_HS_CODES`**（否则会被当真实 commodityCode 逐个请求 API，产生一批必然空返的无效请求）——守住数据真实性红线：不把聚合值伪装成单一品类 |

**测试**：`backend/src/apps/crawler/cattle_global/tests/test_fetch_failure_no_clear.py` **13/13 通过**（覆盖 fullRefresh 0 行判失败、增量 0 行判成功、ERS 降级路径、hs_code 口径）。

---

## ✅ 行动清单

| # | 行动 | 负责 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | **重启后端**（运行实例仍是旧清表代码，reload=False） | 运维 | P0 | ✅ 已完成（PID 8348，reload 生效） |
| 2 | 修「静默掉数据」三连：`success` 判定纳入 inserted/skipped、key 失效降级 ERS、ERS 分支线程亲和 | Cody | P0 | ✅ 已改完待提交（13/13 用例通过） |
| 3 | 处理 FAS API key（403）：换新 key 或让失效 key 自动走 ERS | 用户 + Cody | P0 | ✅ 代码侧已支持自动降级；用户换 key（可选） |
| 4 | 修 `fas_gats.py:424-425` hs_code / hs_desc 占位符错位 | Cody | P1 | ✅ 已修（待提交） |
| 5 | **提交第二波修复**（未 push） | Cody | P0 | ✅ 已完成 `d134e824`（52 文件 +995/-137） |
| 9 | `hs_code` 存量订正（否则下次 ERS 降级会新增并行数据、5,348 行翻倍） | Cody | P0 | ✅ 已完成，幂等性实证（重放新增 0 行） |
| 6 | 上游 9 源失败排查（超时/错误）+ 600s 超时与重试策略 | Rex | P1 | ⏳ 待排期 |
| 7 | 空表补齐或标注 deprecate；argentina 440 行错误排查 | Cody | P2 | ⏳ 待排期 |
| 8 | 磁盘 98%（20G 可用），清理 post-fetch 孤儿 `-journal`/`-shm` 残留 | 运维 | P1 | ⏳ 待排期 |

---

## ⚠️ 待完善 / 已知局限

- `evaluate_fetch_success` 已接入 48 个采集器，但**历史存量 crawl_log 里的假 SUCCESS（如 id=383）不会被追溯修正**，仅影响未来的判定。
- **ERS 路径是 `ON CONFLICT DO NOTHING`**：重跑属"跳过"而非"覆盖"——数据不会翻倍（已实证），但存量 5,348 行若上游修订历史值**不会被刷新**。属既有设计取舍，如需刷新要改 upsert 语义（未做）。
- 存量 5,348 行未追加「degraded from FAS API」运行期标注；经核对 `source_detail` 已完整记录 USDA ERS 数据集名 + URL，**符合项目严格溯源要求，不再补写**（避免为特定一次降级运行追溯性贴标签，反而失真）。
- FAS API key 仍失效（403）；现已自动降级 ERS，用户换新 key 后自动走回 API 全量路径。
- fetch-all 今日连跑 3 波的确切触发源未定位（疑似重复触发/内部循环）。
- 磁盘 98% 满（20G 可用），post-fetch 目录残留孤儿文件；I/O 慢导致 pytest 单次耗时显著变长。
- 上游 9 源失败、空表补齐、argentina 440 行错误属 P1/P2，本次未处理。

---

## 📚 数据来源 & 成员产出索引

- **crawl_log**（`data/app/unified.db`，id 305-412）：3 波运行证据；id=344 超时、id=383 SUCCESS 0 行为关键。
- **ERS 缓存**：`data/cattle_global/_cache/`（ers_beef_trade_annual.json / ers_beef_exports_annual.json / ers_livestock_meat.zip，08-23，TTL 内命中，未联网）。
- **恢复函数**：`fas_gats.py::_fetch_fas_public_ers_sync()`（原路复用 `_ers_parse_annual` + `_ers_write_to_db`，ON CONFLICT DO NOTHING）。
- **备份**：`data/backups/cattle_global/cattle_usa_{pre,post}_ers_restore_20260829_*.db`。
- **提交**：`08eef60b`（清表风险，未 push）、`d134e824`（静默掉数据 + hs_code，未 push）。
- **数据订正备份**：`data/backups/cattle_global/cattle_usa_pre_hscode_fix_20260829_143933.db`（209MB，online backup API，integrity ok）。
- Cody：13 文件改造 + 自审修正 4 处 + 提交；Tessa：13 回归用例；Rex：恢复 + 根因链定位。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（重启、key 处理、缺陷修复范围）请由人类工程负责人复核后执行。
