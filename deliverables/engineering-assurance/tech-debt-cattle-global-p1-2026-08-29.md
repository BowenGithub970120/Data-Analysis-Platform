# Cattle-Global 事故后续 P1/P2 收尾报告（argentina 440 修复 + 空表/上游/磁盘盘整）

**日期**：2026-08-29（16:10） **工作流**：事故响应后续 + 技术债盘整（混合流） **参与成员**：Zhen（主理人，经用户授权直接接手执行；Cody / Rex 本轮因平台 429 限流未产出，本报告全部结论由主理人实测得出并如实标注）

---

## 📌 TL;DR

- **argentina「440 rows error」根因定位并修复**：三个缺陷叠加（上游文件表头改为两行结构后，解析器丢契约列名映射；行键缺 `year/month`；`_insert_rows` 的白名单标识符处理拒绝全部西语契约列名）。修复后离线复现 `ok=439 err=1`（尾行无年月被合规拒收），**magyp_industry_indicators 数据解冻**：live 库已回填 2026-06/07 两月（437→439 行，MAX period 2026-07），integrity ok，幂等护栏（UNIQUE(year,month)）已就位。
- **空表 5 张处置判定**：`china_beef_cost_benefit` 后端零引用（幽灵表名→废弃）；`ipcva_precios_pie` / `aus_*_v2` / `mla_saleyard_prices` 均为**有代码有上游但写入恒 0** 的隐性断链（TRUE_BUG，待派单）；无一张可"编数据填充"——项目红线（非真实数据不解析）无一违反。
- **上游失败源复核**：10:11-11:24 那批失败日志大多是**修复前旧账**（imf_weo UA / brazil IBGE 分片 / AU MLA schema / comtrade 429 退避已在 13:10 修）；仍疑未修：`fao`（4 行错误）、`grain_futures`（11 行错误）、`pasture_weather_125`（117 行错误）、`japan_estat`（98,843 行 skipped 异常）。
- **磁盘**：`data/backups/cattle_global/` 2.2G，可回收候选约 1.2G（post-fetch 3×210MB fas_gats 备份 + 无主 shm/wal/journal 孤儿 + 2 个 ers_restore 中间备份）；**只列清单未删**。
- 严重度：🔴 0 / 🟠 3（argentina 已修待提交、IPCVA/AUS/MLA 三处空表断链、磁盘 98%）/ 🟡 3 / 🟢 1。
- **阻塞/非阻塞**：非阻塞。argentina 修复在 `argentina_magyp.py`（+127/-10，**未提交**，建议经 Cody 复审后提交——涉及审计 #21 标识符处理的安全相关改动）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（argentina 修复完成并回填，待复审提交；3 处空表断链待派单） |
| 阻塞项数量 | 0 |
| 关键行动项 | 5 条 |
| 建议下一步 | ① 复审并提交 argentina_magyp.py 修复 ② 派单修 IPCVA/AUS v2/MLA saleyard 空表 ③ 查 grain_futures/fao/pasture_weather_125 行级错误 ④ 清磁盘 1.2G 候选 ⑤ 定位 fetch-all 3 波触发源 |

---

## 一、argentina「440 rows error」—— 根因、修复、验证（主理人实测）

### 根因（三处叠加，全部离线复现）

1. **上游表头改版，解析器丢契约列名**：MAGyP 行业指标文件自某次改版起把表头拆成「分组行 + 子项行」两行；而 live 表 / `data_cleaner._ARG_MAGYP_COLUMN_MAP` / 前端序列名的契约是合并后的完整名（如 `TRANSFORMACIÓN / Faena Total País (Cabezas)`）。现行 `_clean_col_name` 把子项清洗成下划线名 → 与契约全错位。
2. **行键缺 `year/month`**：`_parse_excel` 只翻译列名，从不生成 `year/month/period` 键；`_insert_rows` 必填校验 `REQUIRED_FIELDS={"year","month"}` 把整份文件全拒。
3. **`_insert_rows` 白名单拒绝西语契约名**：审计 #21 引入的 `_safe_identifier` 白名单（仅字母/数字/下划线）把带空格/斜杠/百分号的契约列名全部回退成 `"col"` → `no such column` 逐行失败。

**三者叠加 → 每波恒定 `440 rows error / 2291 inserted`，`magyp_industry_indicators` 自 2026-05 起静默冻结**（437 行 = 1990-01~2026-05 全量，之后每月 0 更新）。

### 修复（`argentina_magyp.py`，+127/-10，未提交）

| # | 改动 | 说明 |
| --- | --- | --- |
| 1 | `_MAGYP_CONTRACT_COLUMNS` 位置→契约列名显式映射（16 列） | 与 data_cleaner 同源硬编码；列数/列名不符 → 大声报错返回空，不再静默漂移 |
| 2 | `_parse_excel` 用契约列名 + 时间列归一为 `year/month/period` | 新增 `_normalize_time_value()` 支持 Timestamp/"2026-05"/"05/2026"/"May-2026" |
| 3 | 移除无下游消费且破坏 live 表插入的 `_zh` 翻译键 | grep 确认 backend 无任何消费者 |
| 4 | 新增 `_safe_quote_ident()`（黑名单剔除 + 引号包裹），`_insert_rows`/`_ensure_table_dynamic` 改用它 | 注入安全性等价（值参数化 + 引号转义），兼容西语契约名；**仅本模块使用，勿外扩** |
| 5 | fetch 路径加 `CREATE UNIQUE INDEX IF NOT EXISTS uq_magyp_industry_ym(year,month)` | 幂等护栏（2026-08-28 MLA 无约束 INSERT OR IGNORE 失效教训）；存量重复时记 warning 不阻断 |

### 验证（全部实测）

- 解析修复后：440 行，439 行含 year/month/period + 16 个契约列名；首行 `1990-01`，末行 `2026-07`。
- live DDL 临时表：第 1 次 `ok=439 err=1`，第 2 次行数不变（幂等成立）。
- live 库回填：备份 `data/backups/cattle_global/cattle_argentina_pre_magyp_fix_155812.db`（65MB，integrity ok）→ 建唯一索引 → 回填 `ok=439 err=1` → 437→**439** 行，MAX period `2026-05→2026-07`，`PRAGMA integrity_check = ok`。
- ruff：clean（--fix 处理 2 处 UP038）。

---

## 二、5 张从未入库空表 —— 逐张判定

| 库.表 | 现状 | 判定 | 依据（实测） |
| --- | --- | --- | --- |
| `cattle_usa.db.china_beef_cost_benefit` | **表不存在** | 🗑️ **废弃**（幽灵表名） | backend 全仓 **0 处代码引用**；不建表、不抓取，纯监控清单残留 |
| `cattle_argentina.db.ipcva_precios_pie` | 0 行；checkpoint 假记 total_rows=1116 | 🟠 TRUE_BUG 待修 | 配置/解析代码齐全（`vista_precios.php?id=1`），但 IPCVA 价格数据自 2023-10-31 停更（gancho 同源），疑似上游页面改版致解析 0 行 + checkpoint 复抄 gancho 计数 |
| `cattle_australia.db.aus_slaughter_v2` / `aus_meat_prod_v2` | 0 行 | 🟠 TRUE_BUG 待修 | ABS 适配器有写入路径（LSTOCK_SLAUGHT/LSTOCK_MEAT），上游活跃 → 疑似 ABS v2 端点/解析断链 |
| `cattle_mla.db.mla_saleyard_prices` | 0 行 | 🟠 TRUE_BUG 待修 | `australia_mla.py:761` 有建表 DDL、collector 已登记；写路径疑似在 report6 去重迁移后未接通 |

**红线检查**：无一张需"编造数据"填充，均不违反「非真实数据不解析」原则。

---

## 三、上游失败源复核（分类，基于 13:10 三修 + 本会话证据）

| 源 | 最近一轮 | 判定 |
| --- | --- | --- |
| imf_weo | 0 行 `5 rows error` | ✅ **ALREADY_FIXED**（13:10 修 UA 被网关过滤；待下次调度验证） |
| brazil | 15 行错误/39,312 插入 | 🟡 部分修复（IBGE 分片已修）；15 行行级错误待查 |
| australia_mla / comtrade | 600s 超时 | ✅ **ALREADY_FIXED**（schema/toDate、429 退避已修；超时是 600s 上限触发，见第四节） |
| IPEA / SENACSA / DAFF | — | ⛔ **ENV_BLOCKED**（502 / Joomla 无数据 / SSL EOF，13:10 实测），勿重复投入 |
| fao | 0 行 `4 rows error` | 🟠 待查：FAOSTAT 主体已恢复（Trade zip 200），4 行错误可能是解析边界 |
| grain_futures | 0 行 `11 rows error` | 🟠 待查（行级错误未落日志） |
| pasture_weather_125 | 117 行错误/14,608 插入 | 🟠 待查（错误量偏大） |
| japan_estat | 98,843 skipped / 47,876 插入 | 🟠 待查（skipped 量异常大，疑似 11 行坏数据引发连锁跳过） |
| mars / us_drought / nass_cattle_inventory | `disk I/O error` | ✅ 环境问题（当时 C 盘 100% 满），磁盘已清，待下次调度验证 |

---

## 四、600s 超时策略建议 + 3 波触发源

- **现状**：`base_collector.py` 单源 600s 超时；comtrade/mla 各自吃满 600s，一轮 45 源被拖到 25-30 分钟。
- **建议（最小可行）**：分级超时——批处理型大源（comtrade/mla/fao/grace）保留 600-900s；轻量源（cftc*cot/wb_pink_sheet/ers*\*）压到 120s；fetch-all 并发上限维持 5。不做任务级调度改造。
- **3 波触发源**：**未定位**（疑似前端多次点击/任务队列重入；`fetch-all` 路由未见显式循环）。列为待查项——建议查前端采集控制台「一键更新」按钮的防重复点击 + fetch-all 任务去重（job 幂等键）。

---

## 五、磁盘清理候选清单（只列不删，删除需用户确认）

`data/backups/cattle_global/` 共 2.2G：

| 候选 | 大小 | 说明 |
| --- | --- | --- |
| `post-fetch/cattle_usa_fas_gats_full_refresh_20260829_{115607,115939,120007}.db` | 3×~210MB | 同一天同一库的 3 份恢复期备份，冗余 |
| `post-fetch/cattle_europe_agridata_*_103013.db-{shm,wal}`、`*_112407.db-journal`、`cattle_usa_fas_gats_*_103503.db-{shm,wal}` | ~100KB | **无主孤儿**（主 .db 已在事故中消失），纯残留 |
| `post-fetch/tmp*_climate_mjo_merge_*.db*` | ~150KB | 临时合并产物 |
| `cattle_usa_post_ers_restore_20260829_115847.db` | 210MB | ers_restore 之后的中间态，`pre_hscode_fix`（210MB）已覆盖其后所有状态 → 可删 |
| `manual_mla_before_uniq_migration_20260829.db` | 848MB | **建议保留**（唯一可回滚 MLA 去重迁移的副本） |

可回收合计约 **1.2GB**（删后磁盘 98%→约 96%）。删除前仍需按铁律逐项确认。

---

## ✅ 行动清单

| # | 行动 | 负责 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 复审 `argentina_magyp.py` 修复（尤其 `_safe_quote_ident` 安全面）并提交 | Cody | P0 | ⏳ 待复审（限流解除后） |
| 2 | 派单修 3 处空表断链：`ipcva_precios_pie`（含 checkpoint 假记）、`aus_*_v2`、`mla_saleyard_prices` | Cody | P1 | ⏳ 待排期 |
| 3 | 查 `grain_futures`/`fao`/`pasture_weather_125`/`japan_estat` 行级错误（补错误明细日志） | Cody | P1 | ⏳ 待排期 |
| 4 | 删除冗余备份约 1.2G（用户确认后）；清空回收站（1.66G MLA 备份仍占盘） | 用户/运维 | P1 | ⏳ 待确认 |
| 5 | 定位 fetch-all「3 波循环」触发源（前端防重复点击 + job 幂等键） | Rex | P2 | ⏳ 待排期 |
| 6 | `china_beef_cost_benefit` 从监控清单移除（后端零引用） | Cody | P2 | ⏳ 待排期 |

---

## ⚠️ 待完善 / 已知局限

- argentina 修复**未提交**，且 `_safe_quote_ident` 是审计 #21 标识符白名单的安全相关放宽（黑名单+引号包裹等价注入防护），**必须经 code-reviewer 复审后再入库**。
- 上游失败源中 imf_weo/brazil/MLA/comtrade 属"已修待验证"——真正结论要等一次新的全量调度（磁盘 98% 下不建议立即跑）。
- 3 波循环触发源未定位；IPCVA 上游页面结构变化未拉 HTML 实证（时间盒限制，留待派单时做）。
- 磁盘仍 98%（20G 可用），pytest 单套 5-10 分钟；清 1.2G 后可缓解。
- 本轮因 Cody/Rex 双双 429 限流，全部结论为**主理人直接实测产出**，未走成员独立分析。

---

## 📚 数据来源 & 成员产出索引

- **离线复现**：`%TEMP%/_magyp_probe.xlsx`（官方 URL 下载 103KB）+ 项目自身 `_parse_excel`/`_insert_rows`（440→439 ok/1 err 实证）。
- **live 库**：`data/cattle_global/cattle_argentina.db`（回填前后对比：437→439，MAX 2026-05→2026-07，integrity ok）。
- **备份**：`data/backups/cattle_global/cattle_argentina_pre_magyp_fix_155812.db`（65MB）。
- **crawl_log**（`data/app/unified.db`）：440 错误 3 波恒定证据；`system_logs` 10:19:38 `base_collector` 503.56s 中止。
- **契约**：`data_cleaner.py::_ARG_MAGYP_COLUMN_MAP`（16 键）、live 表 DDL、`argentina_magyp.py`。
- **成员产出**：Cody（code-reviewer）与 Rex（sre-engineer）本轮因 429 限流无产出；13:10 的 8 条爬虫故障复核记录见当日 memory 与 `deliverables/cattle-crawler-triage-2026-08-29.md`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（删除备份、提交安全相关改动）请由人类工程负责人复核后执行。
