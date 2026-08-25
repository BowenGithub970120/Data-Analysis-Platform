# 客观受限项闭项审计报告（外部源受限项复核）

**日期**：2026-08-24 **工作流**：闭项审计（外部源受限项复核，适配自技术债评估 SOP-5） **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Rex（SRE 工程师）、Tessa（测试专家）、Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- **核心结论：原 5 项"客观受限（源/网络阻塞，非代码问题）"标签经本次独立复核不成立。** 外部阻塞（FAO 403/521、MAG/INAC 不可达）现已消散（实测 HTTP 200），但真实执行后暴露：① FAO Trade 与 ② MAG resumen_precios **源可达却落地 0 行**，③/④ 实为代码缺口——仅 ⑤ uruguay 真正落地（33,670 行）。
- **严重度分布**：🔴严重 2 项（①FAO 0 行 / ②MAG 0 行）／ 🟠高 1 项（③Japan 源错配+缺出口）／ 🟡中 1 项（④GRACE 缺下载器+门控）／ 🟢低 0 项；另有 1 项（⑤）已闭环。
- **阻塞 / 非阻塞**：原"外部阻塞"均已解除；现余 4 项转为**代码缺陷 backlog**，需修复后重跑，而非等待源恢复。
- **一句话**：把这些项从"外部受限观察清单"移回"代码缺陷 backlog"。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                           |
| ---------- | ------------------------------------------------------------------------------ |
| 整体评级   | 🟡 有条件通过（审计本身成功揭示真相；5 项中仅 1 项真正闭环，4 项实为代码缺陷） |
| 阻塞项数量 | 原 5 项"外部阻塞"已全部解除；现 4 项转为代码缺陷待修                           |
| 关键行动项 | 4 条（修复 FAO/MAG 解析、Japan 加出口+核实 Comtrade、GRACE 补下载器+放宽门控） |
| 建议下一步 | 将 ①/②/③/④ 移回代码缺陷 backlog，按 P0→P1 修复后重跑；⑤ 标记闭环               |

---

## 一、复核方法 & 可达性探测（Rex）

沙箱实测确有外网。独立 `curl` 复核（与主理人二次复核一致）：

| 源 | URL | 状态 |
| --- | --- | --- |
| ① FAO Trade zip（新 Normalized 路径） | bulks-faostat.fao.org/.../Trade*CropsLivestock_E_All_Data*(Normalized).zip | **200** ✅ |
| ② MAG 真源 | www.mercadoagroganadero.com.ar | **200** ✅ |
| ⑤ INAC（uruguay） | www.inac.uy/inac/DIAEUtils | **200** ✅ |
| ③ e-Stat API（沙箱） | api.e-stat.go.jp/rest/3.0/app/json | 000/超时（需生产机复核；且代码实际走 Comtrade，见 §三-③） |
| ④ JPL PO.DAAC（沙箱） | podaac-tools.jpl.nasa.gov/drive/... | 000/超时（需人工下载 CSV） |

**结论**：原 2026-08-23 记录的 403/521/timeout 故障已消散，外部阻塞解除。

---

## 二、执行验证结果（主理人在沙箱真实跑了一遍，先备份后写）

| 项 | 源可达 | 执行动作 | 落地行数 | 复核结论 |
| --- | --- | --- | --- | --- |
| ① FAO Trade 灌数 | 200 | `run_faostat_trade_sync(cattle_fao.db)` | **0**（`faostat_trade` 表仍空） | 代码/过滤缺口 |
| ② MAG resumen_precios | 200 | `fetch_argentina_mag(full_refresh=True)` | **0**（目标表未刷新；表内 4813 行为历史存量） | 代码/数据契约缺口 |
| ⑤ uruguay（fetch-all 子项） | 200 | `fetch_uruguay(full_refresh=False)` | **33,670**（weekly 2256 + dressing 31339 + export 130） | ✅ 已闭环 |
| ③ japan_estat_trade | 未执行（沙箱 e-Stat 超时；代码走 Comtrade） | — | — | 代码缺口 |
| ④ GRACE 真数据 | 未执行（JPL 不可达） | — | — | 代码缺口 |

> 备份：三库已备份至 `data/cattle_global/_backups_blocked_closure_2026-08-24/`；FAO 另由适配器自备份 `_backups_faostat/`。执行未造成数据损坏（①/② 落 0 行，原存量未动）。

---

## 三、逐项详情（合并 Cody / Archi / Rex / Tessa）

### ① FAO Trade 灌数 — 🔴 实为代码缺陷（源已通，落地 0 行）

- **Cody**：`run_faostat_trade_sync`/`sync_faostat_trade`/`parse_faostat_trade` 逻辑完整、幂等（scoped DELETE source='FAOSTAT' + INSERT OR REPLACE，UNIQUE(country_code,date,source)）。但 `parse_faostat_trade` 过滤 `Item=Beef & Element=Import/Export Quantity` → 本次 0 行命中；`skipped_no_m49=0` 说明 area 识别正常，问题在 **item/过滤不匹配**（Trade_CropsLivestock 数据集可能以 "Bovine meat"/"Beef and Veal" 等不同命名）。
- **执行实况**：`FAO_RESULT {'rows':0,'skipped_no_m49':0}`。
- **额外隐患**：`run_faostat_trade_sync` 未被 `fetch_all` 调用（fao_collector 仅调 `run_faostat_sync`），恢复后 fetch-all 不会自动灌数。
- **SEV**：2（Rex）。**修复**：核对 Trade 数据集 item 命名并修正过滤器；确认 `_area_m49` 覆盖；补契约测试后重跑。

### ② MAG resumen_precios — 🔴 实为代码/数据契约缺口（源已通，目标表 0 新增）

- **Cody**：端点 `haciinfo000225` 已配；动态 schema（无 DDL，运行时由 HTML 表头推导）+ `row_hash` 幂等；MAG 改版会静默变形（ADR-002 纯度不受影响，因其属 MAG 独立命名空间）。
- **执行实况**：adapter 跑通（`inserted=49` 分布于 movimientos/entrada_consignatario 等表），但 **`mag_resumen_precios` parsed 0 rows**（日志："no data rows parsed (source may not have updated yet)"）；表内 4813 历史行未刷新。
- **根因待定**：可能是"源当日未更新"或"解析契约不匹配"——需人工核对 MAG 当日页。无论如何，"源恢复即自动补齐"的假设不成立。
- **SEV**：3（Rex）。**修复**：核查 resumen_precios 端点当日返回；补 HTML 快照契约测试（Tessa）。

### ③ japan_estat_trade — 🟠 数据源错配 + 缺出口（闭项标签指向错误源）

- **Cody**：抓取/解析/落库（`japan_estat_trade`）完整，但**数据源是 UN Comtrade（`comtradeapi.un.org/public/v1/preview`），不是 e-Stat**；仅采 `flowCode='M'`（进口），**exports 从未写入**；匿名端点严格限流且无 subscription-key 容错。
- **Archi**：升级正式 `ESTAT_APP_ID`（现为测试 id）；e-Stat `getStatsData` 加指数退避重试；表结构保持。
- **根因**：闭项称"需访问 e-Stat 重抓"——错误；真正依赖是 **Comtrade 可达性**，且缺出口数据。
- **SEV**：3。**修复**：恢复动作改指向 Comtrade；补 exports 采集；在生产采集机验证 Comtrade 可达。

### ④ GRACE 真数据 — 🟡 缺下载器 + 过期门控（代码+人工双前置）

- **Cody**：`grace_tws` 真表有完整解析落库逻辑（`_parse_grace_csv`），handler/api 直读真表（无 mock 屏蔽）——并非"完全没写"。但仅读本地硬编码 `data/grace/GRCTellus.JPL...202501...csv`（目录不存在）→ 走 `_simulate_grace`（已禁用）→ 真表恒空；**无 HTTP 下载代码**；且 `>6 个月回退模拟`门控会让任何旧 CSV 也被吞掉（硬编码文件名止 2025-01）。
- **Archi**：唯一需**架构层新增下载器**（NASA JPL / PO.DAAC CSV 或 API），落盘后再走现有 `_parse_grace_csv`；保留 `source='GRACE_JPL'`、禁合成。
- **SEV**：3。**修复**：新增 JPL CSV 下载器；放宽/去掉 >6 月门控；人工把 CSV 放到 `data/grace/`；取消 `api/router.py:216` 注释恢复 `grace_router`。

### ⑤ uruguay（fetch-all 真实全量子项）— 🟢 已闭环

- **执行实况**：`fetch_uruguay` 落地 33,670 行（weekly slaughter 2256 + dressing 31339 + export 130）；INAC 现 200 已恢复。
- **brazil**：部分为子模块 error 但数据已入库（partial），标记 closed/partial。
- **Rex 附注（yfinance cookie 并发互毁缓解）**：`yfinance_guard.yf_call` 全局 `threading.Lock` 已落地；b3_beef_stocks 与 grain_futures 用专用 Semaphore 串行；cookie 目录隔离；fetch-all 后检查 yfinance `rows_errors` 命中 "cookie/crumb" 即重启该 worker 重试一次；连续 N 次即告警。

---

## 四、架构与测试（Archi / Tessa 摘要）

**Archi — 架构决策**：

- GRACE 是唯一需架构层新增下载器的项；其余靠代理/重试/缓存/mirror 即可恢复。
- **fetch-all 语义升级建议**：当前"任一子模块 error → 整源 FAILED"掩盖"数据已落地"事实（今日 brazil 即此）。建议：`FetchStatus` 增 `PARTIAL`；collector 返回 `{succeeded_submodules, failed_submodules}`；外部阻塞（如 uruguay INAC）标记 `external_blocked` 而非笼统 FAILED，区分"源不可达"与"部分成功"。
- **溯源纯度约束（不可破坏）**：ADR-021 隔离铁律（表必含不可变 `source` 列、复合 UNIQUE 含 source、scoped DELETE）；ADR-002 MAGyP 纯度（magyp\_\* 冻结表禁触碰，mag_resumen_precios 属 MAG 独立命名空间，切勿跨灌）。

**Tessa — 测试现状与建议**：4 个适配器**当前零测试覆盖**（无单测/契约测试），但解析多为纯函数或可 mock 协程，**离线可验证性良好**。建议补齐 fixture/内存 DB 契约测试：

- FAO：`parse_faostat_trade`（最小 fixture zip 断言返回结构）、`_area_m49`（中国=156/印度=356/韩国=410/日本=392 防漂移）、`sync_faostat_trade`（UNIQUE 隔离 + code=0 跳过）、`run_faostat_trade_sync`（monkeypatch 端到端）。
- MAG：`_parse_mag_html`（HTML 快照断言行数/字段名/小计过滤/占位符处理）。
- Japan：抽出 `_parse_comtrade_preview(json)` 纯函数单测 + aiohttp 桩断言映射。
- GRACE：`_parse_grace_csv`（fixture CSV 断言经纬度/日期转换/落库）+ 验证 2026-08-24 治理"模拟模式返回 skipped"。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 FAO Trade 解析过滤器（核对 Beef item 命名 / M49 覆盖），补契约测试后重跑 `run_faostat_trade_sync` | Cody + Tessa | P0 | 本周 |
| 2 | 核查 MAG resumen_precios 端点当日数据 + 修复解析，补 HTML 契约测试 | Cody + Tessa | P0 | 本周 |
| 3 | Japan trade：恢复动作改指向 Comtrade + 补 exports 采集 + 生产机验证 Comtrade 可达 | Cody + Archi | P1 | 两周内 |
| 4 | GRACE：新增 JPL CSV 下载器 + 放宽/去掉 >6 月门控 + 人工落 CSV + 恢复 grace_router | Archi + Cody | P1 | 两周内 |
| 5 | fetch-all 升级 PARTIAL/子模块级语义 + `external_blocked` 标记（区分源不可达与部分成功） | Archi | P2 | 排期 |
| 6 | 将 ①/②/③/④ 从"外部受限观察清单"移回代码缺陷 backlog | team-lead | P2 | 本周 |

---

## ⚠️ 待完善 / 已知局限

- 沙箱执行验证仅覆盖 ①/②/⑤；③ 沙箱 e-Stat 超时未跑（代码实际走 Comtrade），④ JPL 不可达未跑。
- ③ 的真实依赖（Comtrade 可达性）未在生产采集机验证。
- ② 的 0 行可能是"源当日未更新"而非代码缺陷——需人工核对 MAG 当日页确认。
- 执行日志保留于 `data/cattle_global/_run_faostat_trade.log`、`_run_mag.log`、`_run_uruguay.log` 供复盘。
- 备份：`_backups_blocked_closure_2026-08-24/`（三库全量）+ `_backups_faostat/`（FAO 自备份）。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：4 项代码就绪度审查，发现 ① 过滤 0 行、② 动态 schema、③ 源错配+缺出口、④ 缺下载器+门控等代码侧缺口（含具体文件:行）。
- **Archi（架构师）原始产出**：外部依赖拓扑、恢复架构建议、GRACE 下载器、fetch-all PARTIAL 语义、ADR-021/ADR-002 纯度约束。
- **Rex（SRE）原始产出**：可达性探测（200/200/200）、逐项 Runbook、SEV 评级、yfinance cookie 缓解、闭项建议。
- **Tessa（测试专家）原始产出**：4 适配器零覆盖评估 + fixture/内存 DB 契约测试清单。
- **Docu（文档师）原始产出**：报告结构草案 + 闭项叙事 + 行动清单草案。
- **主理人（Zhen）**：独立可达性复核、沙箱真实执行验证（①/②/⑤）、去重合并与汇编。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
