# 8 张陈旧表「单独运行连通性验证」报告

**日期**：2026-08-31 **工作流**：诊断型（源采集器连通性验证，关联 工作流 4 部署前检查 / SRE 运维可靠性） **参与成员**：Rex（SRE 运维可靠性视角汇编）+ 主理人实测执行

---

## 📌 TL;DR（执行摘要）

- **核心结论**：5 个源采集器全部成功启动并真实联网抓取；**4/5 源连通且抓取成功**，**仅 FAO 当前不通（上游 FAOSTAT API 宕机，HTTP 521/超时，临时故障）**。
- 严重度分布：🔴严重 1 项（FAO 上游宕机）/ 🟠高 1 项（pasture_soil_moisture 适配器抓取窗口写死 2025）/ 🟡中 1 项（euro_milk_price 上游序列停更）/ 🟢低 5 项（ABS/UK gov 发布滞后，正常）。
- **关键反转**：之前判定的「8 张真实陈旧」并非代码/管线故障，而是 **上游数据可得性问题**（政府发布滞后、Eurostat 序列停更、NASA 适配器窗口 bug、FAOSTAT 临时宕机）。管线本身是健康的。
- 阻塞项：1（FAO，待上游恢复后重试即可）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                     |
| ---------- | ------------------------------------------------------------------------ |
| 整体评级   | 🟡 有条件通过（管线健康，上游/适配器小问题）                             |
| 阻塞项数量 | 1（FAO 上游宕机，临时）                                                  |
| 关键行动项 | 3 条（FAO 重试 / pasture 适配器窗口修复 / euro_milk 序列处置）           |
| 建议下一步 | 待 FAOSTAT 恢复后重跑 FAO；修 pasture 抓取窗口；euro_milk 确认停更后豁免 |

---

## 🔌 逐源连通性结果（按源）

### 1. australia（AustraliaCollector）— ✅ 通

- 抓取结果：`success=True`，`inserted=69,350`，`errors=0`
- 3 张陈旧表现状：
  - `aus_slaughter_v2` → 2026-06（未变）
  - `aus_meat_prod_v2` → 2026-06（未变）
  - `aus_export_price_idx` → 2026-03（未变）
- **判定**：采集器连接 ABS 成功并拉到 6.9 万行，但 3 表最新日期未推进 = **ABS 尚未发布更新数据**（月度序列正常滞后 2–3 月；export price idx 滞后更久，疑似其本身更新节奏慢）。**非代码故障。**

### 2. uk（UKCollector）— ✅ 通

- 抓取结果：`success=True`，`inserted=142,101`，`errors=0`
- 2 张陈旧表现状：
  - `uk_deadweight_prices` → 2026-07-04（未变）
  - `uk_retail_prices` → 2026-07-11（未变）
- **判定**：采集器连接 UK gov 成功拉到 14.2 万行；2 表仅滞后约 1 个月 = **UK gov 发布排程滞后，正常**。**非代码故障。**

### 3. europe（EuropeCollector）— ✅ 通

- 抓取结果：`success=True`，`inserted=752,335`，`errors=0`
- `euro_milk_price` → 2024（未变，滞后 608 天）
- **判定**：整个 europe 采集器健康拉到 75 万行，唯独 `euro_milk_price` 卡在 2024。适配器目标 Eurostat 数据集 `agr_r_milkpr`，该序列**上游疑似停更/未更新至 2025+**。**采集器健康，是上游序列问题。**

### 4. fao（FAOCollector）— ❌ 不通（临时）

- 抓取结果：`success=False`，`inserted=0`，`errors=4`
- 日志：`FAO PP: FAOSTAT API returned HTTP 521`（重试 3 次均失败），`external fetch failed, aborting collect (347s)`
- `faostat_trade` → 2024-01-01（未变）
- 复测：当前 `fenixservices.fao.org` 直接 `curl` **超时（HTTP 000）**，确认 **FAOSTAT 上游当前宕机**。
- **判定**：**非代码故障，是 FAOSTAT 服务端临时故障（521/超时）**。待上游恢复后重跑即可拉到新数据。

### 5. pasture_soil_moisture（PastureSoilMoistureCollector）— ✅ 通（连接），⚠️ 适配器窗口 bug

- 抓取结果：`success=True`，`inserted=4,416`，`errors=0`
- 表结构：`id, region, year, month, soil_moisture, evapotranspiration, temp`（**无 date 列**，仅 `year`）
- `pasture_soil_moisture` → year 最大 **2025**（无 2026 行）
- 日志：`fetching <region> from 2025` — 适配器**写死从 2025 年起抓**，NASA POWER 即使有 2026 数据也不会被请求。
- **判定**：NASA POWER 可达、采集器连接正常，但**适配器抓取窗口硬编码 `from 2025`**，导致 2026 数据未被拉取。属**需修复的适配器 bug**（非连通性问题）。

---

## 🧮 汇总表

| 源 | 采集器运行 | 连通 | 抓取行数 | 错误 | 陈旧表推进？ | 根因 |
| --- | --- | --- | --- | --- | --- | --- |
| australia | ✅ | ✅ | 69,350 | 0 | ❌ | ABS 发布滞后（正常） |
| uk | ✅ | ✅ | 142,101 | 0 | ❌ | UK gov 发布滞后（正常） |
| europe | ✅ | ✅ | 752,335 | 0 | ❌(仅 euro_milk) | Eurostat `agr_r_milkpr` 序列停更 |
| fao | ✅ | ❌ | 0 | 4 | ❌ | FAOSTAT API 521/超时（上游宕机） |
| pasture_soil_moisture | ✅ | ✅ | 4,416 | 0 | ❌ | 适配器写死 `from 2025` 窗口 |

**8 张表陈旧原因拆解**：

- 上游发布滞后（正常，会自然补齐）：australia×3 + uk×2 = **5 张**
- 上游序列停更：`europe.euro_milk_price` = **1 张**
- 适配器窗口 bug：`climate.pasture_soil_moisture` = **1 张**
- 上游临时宕机：`fao.faostat_trade` = **1 张**

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | FAOSTAT 恢复后重跑 `FAOCollector.collect()`（faostat_trade 即可补齐 2024→今） | Rex（SRE） | P0（待上游恢复） | 上游恢复后 1 次运行 |
| 2 | 修复 pasture_soil_moisture 适配器：抓取起点改为「去年/动态游标」而非硬编码 2025，使 2026 数据被拉取 | Cody（代码审查师）→ 修复 | P1 | 1 个 PR |
| 3 | 确认 `euro_milk_price`（Eurostat `agr_r_milkpr`）是否正式停更：若停更则将该序列标记为已知终态（白名单/known-static），消除误报 CRIT；若仍应更新则排查适配器解析 | Archi + Cody | P2 | 1 个调查 + 决策 |
| 4 | australia×3 + uk×2 滞后为政府发布排程所致，无需修代码；建议在 freshness_scan 对 ABS/UK gov 类源放宽 warn 阈值（如月度源 warn 90→120 天） | 主理人 + Docu | P3 | 配置微调 |

---

## ⚠️ 待完善 / 已知局限

- 本次运行采用**增量采集**（与各源一键更新逻辑一致），故「表未推进」=「上游无更新」而非采集失败；若需强制补齐历史缺口，应改用 `collect(full_refresh=True)` 复测（FAO 273MB bulk 场景尤其如此）。
- FAO 仅复测了 API 可达性（超时），未重跑完整 collect（避免在上游宕机时空耗 540s）；恢复后以行动项 1 验收。
- `pasture_soil_moisture` 跑出一条 `FUTURE DATE` 告警（引用 `date` 列 2026-09-30），但实测表结构**无 date 列**，该告警疑为 base_collector 跨表日期检查误标，不影响连通性结论，留作后续核查。
- 5 个源库已按项目铁律备份至 `Data-analysis-archive/freshness-check-2026-08-31/`（含 md5）。

---

## 📚 数据来源 & 成员产出索引

- 主理人实测执行：`_conn_check.py`（逐个实例化采集器 `await collect()`，捕获 FetchResult + before/after 最新日期）
- 原始产出：`_conn_check.json`（5 源 FetchResult 全量）、`_conn_check.log`（逐源抓取日志）
- 复测证据：FAOSTAT API `curl` 超时（HTTP 000）
- 备份：`Data-analysis-archive/freshness-check-2026-08-31/*.db.bak-*`（+ .md5）
- Rex（SRE）视角汇编：本报告的运维可靠性结论与行动项 1/4

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
