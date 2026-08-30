# Global Cattle 爬虫一键更新故障排查报告

- **日期**：2026-08-29
- **触发场景**：爬虫控制台「一键采集全部」→ `POST /api/v1/cattle-global/fetch-all` → `full_refresh=True` 全量采集
- **排查范围**：`backend/src/apps/crawler/cattle_global/` 的 8 条疑似故障
- **排查方式**：静态代码复核 + 最小范围上游探针（**全程未触发全量采集**，因 C 盘仅剩 26G）

---

## 一、结论总览

| 指标                                     | 结果                               |
| ---------------------------------------- | ---------------------------------- |
| 排查条数                                 | 8                                  |
| `TRUE_BUG`（本地代码 Bug，已修）         | **5**                              |
| `ENV_BLOCKED`（上游/环境限制，代码无责） | **3**                              |
| `FALSE_ALARM`（误报）                    | 0                                  |
| `UNVERIFIED`（未实测）                   | 0                                  |
| 修改文件数                               | 6（含前序工程师 5 个 + 本次 1 个） |

**最重要的一条结论**：上一轮诊断把失败普遍归因为「上游异常」。复核后发现 **8 条里有 5 条是我们自己的代码问题**，且全部可修。

---

## 二、复核结论总表

| # | 数据源 | 判定 | 根因 | 证据 | 是否修复 |
| --- | --- | --- | --- | --- | --- |
| 1 | **IMF WEO** | `TRUE_BUG` | 自定义 User-Agent 被 IMF 网关过滤 | 实测：UA=`cattle-global/1.0` → 403；不覆盖 UA（httpx 默认）→ 200，返回 157KB 真实数据；浏览器 UA → 403 | ✅ 已修 + 已实测验证 |
| 2 | **Brazil IBGE** | `TRUE_BUG` | SIDRA API 单次请求上限 50,000 个值，州级 `n3/all` + `/p/all` 超限 → 400 | 代码分片逻辑 + 上游 API 约定；州级单请求实测 80~105s / 约 13MB JSON | ✅ 已修（静态复核） |
| 3 | **AU MLA** | `TRUE_BUG` | ① `reports_index` 表 schema 陈旧缺 `parameter` 列；② API 对 `toDate` 有边界校验（report5/6 需 `< today`，report10 需 `≤ today-7`） | 实测：`PRAGMA table_info` 显示列为 `parameters_json`，0 行；代码注释记录的 API 500 报错文案 | ✅ 已修 + 已实测验证 |
| 4 | **Comtrade** | `TRUE_BUG` | 缺 429 退避策略；全量扫描 9504 切片撞限流后仍持续遍历，打爆配额 | 代码 `_slice_done` 与退避逻辑复核 | ✅ 已修（静态复核） |
| 5 | **AU MLA 数据膨胀** | `TRUE_BUG` | `mla_report6_indicators_by_saleyard` 建表无 UNIQUE/主键，`INSERT OR IGNORE` 完全失效 | 实测：826.6 万行 → 全列 DISTINCT 后仅 131.4 万行，**膨胀 6.3x** | ✅ 已修 + 已执行迁移 |
| 6 | **Brazil IPEA** | `ENV_BLOCKED` | 上游网关返回 502 | 实测：`GET /api/odata4/ValoresSerie(...)` → **HTTP 502**，耗时 31.3s。我们 timeout 设 60s，余量充足，非本地超时 | ❌ 无需修 |
| 7 | **Paraguay SENACSA** | `ENV_BLOCKED` | 本土源是 Joomla CMS 页面，无结构化数据可解析 | 实测：`/estadisticas` → HTTP 200，75,890 bytes，`text/html`，Joomla 生成页。适配器已设计降级到 Comtrade | ❌ 无需修（可配 `PARAGUAY_SENACSA_DATA_URL` 绕过） |
| 8 | **South Africa DAFF** | `ENV_BLOCKED` | 上游站点 SSL 握手失败，连接层不可达 | 实测：`ConnectError: [SSL: UNEXPECTED_EOF_WHILE_READING]`，耗时 3.1s | ❌ 无需修（可配 `SA_DAFF_DATA_URL` 绕过） |

### ⚠️ 特殊状态变更：FAOSTAT（原阻塞项已恢复）

项目长期记忆中记录 FAOSTAT 为「Trade zip 403 + fenixservices 521」的**旧阻塞项**。本次实测发现**该阻塞已解除**：

```
HTTP 200   content-length: 273,514,210 (273MB)
content-type: application/x-zip-compressed
magic bytes: b'PK\x03\x04'  → 合法 zip，流式下载正常
```

**判定**：从 `ENV_BLOCKED` 变更为 **可恢复**。代码侧 `ensure_trade_zip` / `parse_faostat_trade` / `run_faostat_trade_sync` 此前已就绪，可直接灌数（见第五节）。

---

## 三、变更清单

### 本次（2026-08-29 主理人接手后）

**`infrastructure/adapters/australia_mla.py`**

| 改动 | 说明 |
| --- | --- |
| `_ensure_mla_tables()` 探测方式重写 | `SELECT parameter ... + except Exception` → `PRAGMA table_info()`。原写法会吞掉磁盘 I/O 错误、`database is locked` 等非 schema 异常并误触发 `DROP TABLE`；新写法对不存在的表返回空而不抛异常，只在实际缺列时才 DROP。同时符合项目 ADR-002（禁裸 except） |
| 新增 `REPORT_UNIQUE_KEYS` 配置 | 声明 report6 的业务唯一键 `(calendar_date, species_id, saleyard_id, indicator_id)` |
| `_ensure_table_dynamic()` 支持 UNIQUE | 命中配置的表建表时附加 `UNIQUE(...)`。此前该表无约束，`INSERT OR IGNORE` 无从判断冲突 |
| `_batch_insert()` 支持 UPSERT | 有唯一键且存在非键列时走 `INSERT ... ON CONFLICT(...) DO UPDATE SET ...`（上游修订历史值时应覆盖），否则保持原 `INSERT OR IGNORE` |
| 新增 `_migrate_report_unique_keys()` | 存量库一次性迁移：检查缺 UNIQUE → **备份（失败则中止）** → 建带约束新表 → `INSERT OR IGNORE` 回填（靠约束自动去重）→ DROP 旧表 → RENAME → 重建索引 |
| `fetch_australia_mla()` 挂载迁移 | 在 `_ensure_mla_tables(conn)` 之后调用 |

### 前序工程师（已落盘，本次复核确认）

| 文件 | 改动 | 对应问题 |
| --- | --- | --- |
| `imf_weo.py` | 删除 headers 中的 `"User-Agent": "cattle-global/1.0"`，沿用 httpx 默认 UA | #1 IMF WEO 403 |
| `brazil_ibge.py` | `/p/all` 自动拆分为按年分片（1997→当年，每批 4 季度），拆出 `_fetch_table_1092_state_batch()`；单批 400 时 warn 跳过不中断；httpx timeout 120→180s | #2 IBGE SIDRA 400 |
| `australia_mla.py` | `TO_DATE_LAG_DAYS = 8`，窗口末端统一回退 8 天 | #3 MLA toDate 边界 |
| `http_client.py` | 新增 `RateLimitError(TransientError, RuntimeError)`；429 改抛该异常，走分钟级退避（30/60/120…s，上限 300s），区别于 5xx 秒级退避（上限 120s） | #4 Comtrade 429 |
| `comtrade_adapter.py` | 接住 `RateLimitError` → 置 `rate_limited=True` 中止本轮扫描（4 层循环均 break），已完成切片靠 `_slice_done` 下轮续跑 | #4 Comtrade 429 |

---

## 四、MLA 数据库瘦身（实测结果）

`cattle_mla.db` 从 848MB 膨胀到 889MB 的根因已定位并解决。

| 阶段                       |      行数 |     文件大小 |
| -------------------------- | --------: | -----------: |
| 迁移前                     | 8,266,409 |     999.0 MB |
| 迁移后（加 UNIQUE + 去重） | 1,313,730 |   1,047.5 MB |
| VACUUM 后                  | 1,313,730 | **183.0 MB** |

- **去重 6,952,679 行**（占原总量 84.1%）
- **净释放 816 MB**（缩减 81.7%），VACUUM 耗时 4.5s
- 完整性检查 `ok`，索引 `idx_r6_ind_date` 已重建
- `UNIQUE(calendar_date, species_id, saleyard_id, indicator_id)` 已生效

> 注：SQLite 的 `DROP TABLE` 不回收页空间，迁移后文件反而从 999MB 涨到 1047MB，**必须补 `VACUUM`** 才能释放。本次 VACUUM 作为一次性运维操作执行，未写入采集代码（避免每次采集都跑重量级操作）。

### 备份（执行迁移前已完成，符合「删除前先备份」铁律）

| 备份 | 路径 | 大小 | 验证 |
| --- | --- | --- | --- |
| 手动全量备份 | `data/backups/cattle_global/manual_mla_before_uniq_migration_20260829.db` | 889 MB | 行数一致 + `integrity_check: ok` |
| 迁移自动备份 | `data/backups/cattle_global/post-fetch/cattle_mla_mla_mla_report6_indicators_by_saleyard_unique_migration_20260829_130243.db` | 889 MB | 由 `backup_db()` 生成 |

两份备份内容等价（均为迁移前全库），磁盘紧张时可自行删掉其中一份。

---

## 五、遗留问题与后续动作

| 项 | 现状 | 恢复条件 / 后续动作 |
| --- | --- | --- |
| **Brazil IPEA** | 上游 502 | 上游网关问题，只能等巴西 IPEA 自愈。可考虑加长重试间隔或临时下线该源，避免每次全量都白等 31s |
| **Paraguay SENACSA** | 页面可达但无结构化数据 | 若拿到真实数据源 URL，设置环境变量 `PARAGUAY_SENACSA_DATA_URL` 即可绕过 `candidate_urls` 的 HTML 页面。当前已正确降级到 Comtrade，数据不缺失 |
| **South Africa DAFF** | SSL 握手失败 | 站点连接层故障。同上，可设 `SA_DAFF_DATA_URL`。当前已降级到 Comtrade |
| **FAOSTAT** | **已恢复（HTTP 200）** | 阻塞项解除，可执行 `run_faostat_trade_sync()` 灌数。**注意**：zip 273MB，解压后体积更大，执行前确认磁盘余量 |
| **磁盘空间** | C 盘 98% 满 | 用户明示本次不处理。两个 MLA 备份共 1.78GB 可按需清理 |
| **旧表残留** | `cattle_mla.db` 中 `report2_herd` / `report3_slaughter_prod` / `report4_saleyard_arrivals` 与 `mla_report3/4/...` 并存 | 历史上 `report*` → `mla_report*` 迁移的残留。非本次故障成因，建议后续单独清理（需先确认无下游消费者） |

---

## 六、验证方式说明

| 验证项                          | 方式                                          | 性质        |
| ------------------------------- | --------------------------------------------- | ----------- |
| IMF WEO UA 修复                 | 三种 UA 对照请求同一端点                      | **实测**    |
| MLA `reports_index` schema      | `PRAGMA table_info` 只读查询                  | **实测**    |
| MLA report6 膨胀倍数            | `COUNT(*)` vs `COUNT(DISTINCT *)`             | **实测**    |
| 迁移正确性                      | 先在 889MB 副本上试跑，验证通过后才执行生产库 | **实测**    |
| VACUUM 效果                     | 迁移前后文件大小对比                          | **实测**    |
| IPEA / FAOSTAT / SENACSA / DAFF | 只读 HTTP 探针                                | **实测**    |
| IBGE 分片逻辑                   | 上游实测（4 个请求）+ 逻辑复核                | **实测** ✅ |
| Comtrade 429 退避与续跑         | 真实单切片请求 + 内存 sqlite 语义测试         | **实测** ✅ |

### 6.1 IBGE SIDRA 上游实测

| 请求                            | 结果         | 耗时  | 数据量               |
| ------------------------------- | ------------ | ----- | -------------------- |
| 州级 `/p/all`（**修复前路径**） | **HTTP 400** | 1.8s  | —                    |
| 全国级 `/p/all`（对照组）       | HTTP 200     | 87.4s | 12.81 MB / 33,696 行 |
| 州级 2023 分片（**修复后**）    | HTTP 200     | 77.6s | 12.37 MB / 31,104 行 |
| 州级 2024 分片（**修复后**）    | HTTP 200     | 81.4s | 12.37 MB / 31,104 行 |

→ **根因确认**（`/p/all` 超限 400，1.8s 快速失败），**修复有效**（按年分片全部 200 且有数据）。

### 6.2 UN Comtrade 上游实测

`reporterCode=484(Mexico) period=2022 cmdCode=0201 flowCode=X partnerCode=0` → **HTTP 200**，items=4，样本 `primaryValue=1,793,967,273`。上游正常，单切片可用。

### 6.3 续跑语义与退避参数

| 验证项                                 | 结果                                          |
| -------------------------------------- | --------------------------------------------- |
| `_slice_done` 初始态                   | `False` ✅                                    |
| 写入 13 行后 `_slice_done`             | `True` ✅（有数据才标完成）                   |
| 写入 0 行后 `_slice_done`              | `False` ✅（保持 pending，下轮自动补数）      |
| `RateLimitError` 继承 `TransientError` | `True`                                        |
| `RateLimitError` 继承 `RuntimeError`   | `True`（兼容既有 `except RuntimeError` 分支） |
| 429 退避序列                           | 30 / 60 / 120s（上限 300s）                   |
| 5xx 退避序列                           | 1 / 2 / 4 / 8s（上限 120s）                   |

→ 429 撞墙后中止本轮，已完成切片由 `fetch_state` 记录，**失败切片保持 pending，不会留永久缺口**。

---

## 七、代码门禁

| 检查项                             | 结果                                                  |
| ---------------------------------- | ----------------------------------------------------- |
| `py_compile`（Python 3.10 / 3.13） | ✅ 双版本通过                                         |
| `ruff check`                       | 16 → **4**（补 `import sqlite3` 后消除 12 个 `F821`） |

**本次顺带修复**：`australia_mla.py` 一直未 `import sqlite3`，但函数签名大量使用 `sqlite3.Connection` 注解——因文件有 `from __future__ import annotations`，运行时不报错，但静态检查会报 `F821 Undefined name`。补一行 import 后 12 个错误归零。

**剩余 4 项均为既有问题**，非本次改动引入，未顺手修改（超出最小变更范围）：

| 规则 | 数量 | 说明 |
| --- | --- | --- |
| `I001` | 1 | import 块排序（既有） |
| `F401` | 2 | 函数内 `import re as _re` 被判未使用（既有；实为 ruff 对局部 import 的误判，代码实际有用到） |
| `B905` | 1 | `zip()` 缺 `strict=` 参数（既有；补 `strict=True` 会在长度不等时抛异常，属行为变更，需单独评估） |

---

## 八、FAOSTAT Trade 灌数执行（13:36）

### 执行结果

`run_faostat_trade_sync(data/cattle_global/cattle_fao.db)` → **12,814 行，净变化 +0**，耗时 **81.2s**。

- 复用 8/24 的缓存 zip（273MB，**未重新下载**），`INSERT OR REPLACE` 幂等 → 0 变化属正常
- 解析 1714 万行 CSV 采用 `zipfile` **流式读取**（不落盘），磁盘只吃 zip 本身的 273MB
- `skipped_no_m49 = 33`（无 M49 码的 area 被跳过，多为聚合区域 / 别名）
- 备份：`data/cattle_global/_backups_faostat/cattle_fao_20260829_133558.db`（565MB）

### ⚠️ 重要澄清：这不是首次灌数

`faostat_trade` 表**早在 2026-08-24 就已灌过数**（12,814 行，1961–2024）。项目长期记忆里记录的「FAOSTAT Trade zip 403」是 **8/23** 的状态，8/24 已恢复并完成灌数。

因此本次是**幂等重跑验证**（确认流程可用 + 数据一致），不是从零灌数。

### 数据健康检查：15 个关键目标国 2024 年全覆盖

| 国家     | M49 | 2024 出口 (t) | 2024 进口 (t) |
| -------- | --: | ------------: | ------------: |
| 巴西     |  76 |     3,310,818 |        52,826 |
| 美国     | 840 |     1,209,716 |     1,951,497 |
| 印度     | 356 |     1,120,403 |            18 |
| 澳大利亚 |  36 |     1,805,143 |         4,759 |
| 阿根廷   |  32 |       934,121 |         3,098 |
| 新西兰   | 554 |       601,508 |        10,301 |
| 乌拉圭   | 858 |       527,971 |        48,848 |
| 加拿大   | 124 |       529,081 |       226,768 |
| 巴拉圭   | 600 |       447,206 |         9,670 |
| 墨西哥   | 484 |       300,697 |       226,644 |
| 英国     | 826 |       137,387 |       305,935 |
| 南非     | 710 |        49,236 |         4,671 |
| 日本     | 392 |        13,692 |       684,611 |
| 韩国     | 410 |         1,595 |       562,421 |
| 中国     | 156 |        14,772 |     3,590,018 |

量级与常识吻合（巴西/澳洲/印度为出口大国，中国/美国/日本为进口大国）。

### ⚠️ 新发现：聚合区域混在国家数据里（13:58 已修复）

库里 241 个 `country_code` 中，**34 个是非国家聚合实体**（World / 各大洲及其子区域 / 经济联盟），各占 64 行（1961–2024 全年份）。最初只识别出 7 个核心聚合，复核后发现 Northern America / Asia / Western Europe 等仍混在纯国家视图 —— **判定聚合体用 FAOSTAT 官方编码规则：`areacodes` 参考表中 `area_code >= 5000` 即聚合/分组实体**（2026-08-29 实测推导）。

完整 34 个聚合 M49：`1, 2, 5, 9, 11, 13, 14, 15, 17, 18, 19, 21, 29, 30, 34, 35, 39, 53, 54, 57, 61, 97, 142, 143, 145, 150, 151, 154, 155, 199, 432, 722, 901, 902` （World、Africa、Americas、Asia、Europe、Oceania 及其子区域、EU27、LDCs、LLDCs、SIDS 等）。

**修复方案**（用户选定）：表加 `is_aggregate` 标记列，写入打标，查询侧过滤。

**实现**（`faostat_adapter.py`）：

- `AGGREGATE_M49` 常量（34 码，注释注明来源与推导方法）
- `_faostat_trade_ddl()` 加 `is_aggregate INTEGER DEFAULT 0`
- 新增 `_ensure_is_aggregate_col()`：幂等 ALTER + 按现有 `country_code` 回填
- `sync_faostat_trade`：backup_db 后调用迁移，INSERT OR REPLACE 带 `is_aggregate`

**验证**（重灌 52s 后，与官方 areacodes 表交叉核对，漏标 = 0）：

| 项                   | 结果                                    |
| -------------------- | --------------------------------------- |
| 已标聚合实体         | **34 个，全部 `is_aggregate=1`**        |
| 聚合行 / 纯国家行    | 2,145 / 10,669（合计 12,814 不变）      |
| 纯国家 2024 出口 Top | 巴西 331 万 t 第一（**无聚合体混入**）  |
| 含全球视图           | World 1,491 万 t 仍可查（**数据未丢**） |
| 门禁                 | ruff 全过 / py_compile 双版本通过       |

**使用方式**：纯国家查询 `WHERE is_aggregate=0`；需要全球/区域对比时不加过滤。

### 结论

**不需要 `force_download`**：FAOSTAT Trade 是年度数据，当前最新年份为 2024，8/24 的 zip 距今仅 5 天，不会有更新。要拿到 2025 年度数据需等 FAOSTAT 官方发布（该数据集通常滞后一年以上）。

**本次灌数的 565MB 备份已移入回收站**（2026-08-29 13:44，净变化 +0 无回滚价值）；聚合修复重灌又生成一份备份（`_backups_faostat/cattle_fao_20260829_135752.db`，565MB），可同样回收。

### 备份策略优化（14:27，审计 #30 补充）

**问题**：`sync_faostat_trade` 此前**每次调用都全库备份 565MB**——实测 13:57 修复后 14:00 又自动生成一份（连跑任务），每天更新就每天 565MB，磁盘必爆。

**修复**（`faostat_adapter.py`）：

- 新增 `_needs_faostat_trade_migration()`：检查「source 列 + 含 source 复合 UNIQUE + is_aggregate 列」是否齐备
- `sync_faostat_trade` 改为**仅当需要 schema 迁移时才 `backup_db`**；幂等 upsert 不备份

**验证**：跑一次 sync（52.7s），`_backups_faostat/` 文件数 1 → 1，**无新备份生成** ✅

**原则**：全量库备份是重操作，只应挂在 schema 迁移（DROP 重建 / ALTER）等真正破坏性操作前；幂等 upsert 不破坏数据，无需备份。备份目录已清空（两份 565MB 均进回收站）。
