# mag_entrada_consignatario 数据补全修复方案评估

**日期**：2026-07-30 **工作流**：工作流 2（系统设计）+ 工作流 1（代码审查）联合评估 **参与成员**：Archi（架构师）、Cody（代码审查师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：mag_entrada_consignatario 当前表无数值列（仅 `fecha`/`col`/`row_hash`，1029 行，`col` 为静态委托商名单拼接串），根因是抓取 haciinfo000006 时**缺失必需参数 `consignatario`**，导致抓到委托商选择页而非数据报告页；再叠加通用解析器退化 + 首行固化 schema，最终无任何数值入库。修复方案已明确（ADR-1/2/3）。
- 严重度分布：🔴严重 2 项 / 🟠高 2 项 / 🟡中 3 项 / 🟢低 1 项
- 阻塞 / 非阻塞：修复本身**非阻塞现有 Dashboard**，但**阻塞用户要求的"按委托商入场周期数据"展示**；须先后端重采才能上图。
- 关键不确定性：`consignatario` 全量取值（"0"/"TODOS"/留空）需先用 WebFetch 核实，决定「单请求全量」vs「按委托商循环」。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（方案可行，执行前须核实 consignatario magic 值） |
| 阻塞项数量 | 2（🔴 缺参 + 🔴 退化入库） |
| 关键行动项 | 7 条 |
| 建议下一步 | 先 WebFetch 确认 consignatario 全量取值 → 改后端适配器（加参 + 专用解析 + 数值校验）→ DROP 旧表重采 → 前端列表卡 + Top-N 图 |

---

## 🔍 审查发现（按严重度排序，来源 Cody）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性 | argentina_mag.py:274-297 / 108-116 | 请求 haciinfo000006 未传 `consignatario`，抓到委托商选择页（`col`=名单、`fecha`='Consignatario'），非数据报告页 | DATA_SOURCES 增 `consignatario`/`loop_param`；`_build_url_params` 注入该参数 | Cody |
| 2 | 🔴严重 | 正确性 | argentina_mag.py:358-477,741,623-668,784-807 | 退化页无数值列校验即入库；`_inject_fecha` 伪造 fecha；首行 `{fecha,col}` 被 `_ensure_table_dynamic` 固化 schema，永久无数值列 | 解析后断言数值列数≥1，否则报错/跳过；建表前校验 schema 有效性或基于已知列定义建表 | Cody |
| 3 | 🟠高 | 可维护性 | argentina_mag.py:44-144 | 配置仅两种 `date_params`，缺 `extra_params` 扩展点，端点差异只能硬塞 | 增通用 `params` / 枚举循环机制 | Cody |
| 4 | 🟠高 | 正确性 | argentina_mag.py:204-213 + 784-807 | 旧表 schema 固化 + `fetch_state` 标记 completed 跳过重采，增量键无法对齐新 schema | DROP 旧表并重置该 key 的 `fetch_state` 后全量重采（ADR-2） | Cody/Archi |
| 5 | 🟡中 | 正确性 | argentina_mag.py:623-668 | fecha 被伪造（无日期注入 today），标签文本泄漏进 fecha 列 | 仅当确属日期才写 fecha，拒非日期文本 | Cody |
| 6 | 🟡中 | 性能 | argentina_mag.py:148,222 | 若 consignatario 须按委托商循环，~1028×N 请求，量大 | 限流 HTTP_DELAY、超时、批处理；优先确认单请求全量取值 | Cody/Archi |
| 7 | 🟡中 | 可维护性 | argentina_mag.py:403,513-542 | 大量端点特例（混合行 / Consignatario 关键词），通用解析脆弱 | 端点级解析器或 schema 驱动 | Cody |
| 8 | 🟢低 | 安全 | argentina_mag.py:38,274-297 | 现无注入；未来补 `consignatario` 时取值须受信白名单，禁来自抓取 HTML/用户输入；BASE_URL 为 http:// | 硬编码 `consignatario` 白名单；改 https | Cody |

## 🏗️ 架构影响评估 / 系统设计（来源 Archi）

### 需求与目标

- 业务含义：MAG 站点 haciinfo000006 是「每日 × 各委托商(Remitente)活牛入场头数」周期明细表，列应为 `Remitente`/`Localidad`/`Prv`/`En Pie`/`Muertos`/`Caidos`/`Total`，每页对应 `fecha`。
- 现状（已核实 `data/cattle_global/cattle_argentina.db`）：表 `mag_entrada_consignatario("fecha" TEXT,"col" TEXT,"row_hash" TEXT PK)`，1029 行，`fecha` 从 2022-01-03 到末行 'Consignatario'，`col` 为静态委托商名单拼接串，**无任何数值列**。
- 目标：前端以**列表卡（明细表）**展示 + 可选 Top-N 委托商堆叠图；满足用户"展示周期数据"。

### 高层设计

- **数据模型（修正后）**：新列 `fecha, remitente, localidad, prv, en_pie, muertos, caidos, total`（前四 TEXT / 后四 REAL）。主键 `(fecha, remitente)` → `row_hash=md5(fecha|remitente)`，复用 `INSERT OR IGNORE`。⚠️ `_ensure_table_dynamic`(L784) 表存在时 early-return，旧 3 列不会自动扩列。重采前必须 DROP 旧表。
- **适配器修复（已读源码核实）**：
  - 根因①（URL 缺参）：`_build_url_params`(L274-297) 仅处理 `txtFechaIni`/`txtFechaFin` 与 `txtFecha`，对端点 8 从未发 `consignatario`。修复：为端点 8 增加 `params["consignatario"]=<值>`。⚠️ 待核实（交给实现者）：返回"全部委托商"所需 magic 值（"0"/"TODOS"/留空）；若每请求仅返单委托商则须 ~200×~1000 迭代（不可行）；任务背景称"逐期按委托商明细表"，倾向单请求全量——须先用 WebFetch 确认后再落地。
  - 根因②（解析退化）：`_parse_mag_html`(L358-477) 靠"首个 `<th>` 或关键词 Categor/Fecha/Período/Provincia/Consignatario"定位表头；真实表头既无 `<th>` 也不命中关键词 → 解析跳过（今日靠 "Consignatario" 命中选择页才 dump 成 `col`）。修复方向见 ADR-1。
- **前端展示**：`argentina-data.ts` 新增 `magEntradaConsignatarioRows: TableRow[]`（保留 remitente 维度，仿 `magPreciosRucaRows` 保留原始行，勿用 `Record<fecha,number[]>` 塌缩维度）；`allTables['mag_entrada_consignatario']` 直接赋值，日期过滤仿 L525 手写 filter。渲染位 `ArgentinaLiveCattleSection.vue`（省级入场 `magProvinciaOption` 已在此，L212），新增列表卡 + 可选 Top-N 堆叠图，逻辑放 `use-argentina-live-cattle-charts.ts`（仿 magProvinciaOption）。

### 关键决策记录(ADR)

- **ADR-1 解析策略**：端点 8 走**专用解析分支** `if endpoint=='haciinfo000006': _parse_consignatario(html,date)`。理由：真实表头单行非合并、列名不在通用关键词集；扩展通用解析器易误伤其余 10 表、回归风险高，专用分支显式可单测。替代：在 `_is_subheader_row`/`_extract_mag_headers` 关键词补 Remitente/En Pie/Total 并放宽单行表头。后果：多一处分支，零回归。
- **ADR-2 重采 vs 补采**：决策 = **清旧表后全量重采**。理由：旧表无数值列，增量键无法对齐新 schema。替代：ALTER ADD 后仅补新日期。后果：一次性重采成本，之后恢复常规增量。
- **ADR-3 展示形态**：决策 = **列表卡为主 + 可选 Top-N 堆叠图**。理由：用户明确"列表卡"；明细维度多，纯图难表达。替代：纯堆叠图。后果：前端略增但最贴合诉求。

### 可运维性

- 重采：先 DROP 该表（否则不扩列、新列静默丢）；`fetch_state` 中该 key 的 completed 须重置触发重采；增量键 = `fecha`（同其他 MAG 表）。
- 频率：随现有每日 MAG 采集（同 provincia），无需独立调度。
- 告警：复用现有 `errors` 计数；`_parse_consignatario` 返回 0 行或列数≠8 时 `logger.warning`（现有逻辑已含 no-data 告警）。

### 测试策略（给 testing-expert）

- 单测 `_parse_consignatario`：真实 HTML 快照 → 断言行数>0、列集 = {remitente,localidad,prv,en_pie,muertos,caidos,total}、en_pie 为数值。
- 列数断言：修正后表列数 == 8；`(fecha,remitente)` 唯一（无重复 row_hash）。
- 前端：列表卡 prop 渲染 + 空数据空态；Top-N 图数据来自聚合。

### 文档结构

- `argentina_mag.py` L108 注释补 `consignatario` 参数取值说明。
- README/CODE_WIKI 的 MAG 11 表清单补"端点 8 需 consignatario 参数、单请求全量"。
- 本 ADR 归档 `deliverables/engineering-assurance/`。

### 风险与权衡

- 不改代价：该表长期空/假数据，前端缺委托商维度，且 1029 行废数据占用 + 误导分析。
- 改的成本：中低——仅适配器加参数 + 分支、前端加一段；主要不确定性在 `consignatario` magic 值（须先核实，见 2.2⚠️）。风险可控，推荐执行。

---

## ✅ 行动清单（按优先级排序，至少 3 条具体可执行项）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | WebFetch 核实 haciinfo000006 的 `consignatario` 全量取值（"0"/"TODOS"/留空），决定单请求全量 vs 按委托商循环 | 实现者（Arch 协助） | P0 | 核实后定方案 |
| 2 | DATA_SOURCES 增 `consignatario`/`loop_param`；`_build_url_params` 注入该参数（修复根因①） | 实现者 | P0 | 核实后 |
| 3 | 端点 8 专用解析分支 `_parse_consignatario` + 解析后数值列校验（≥1 数值列否则报错/跳过） | 实现者 | P1 | 紧随 #2 |
| 4 | DROP 旧表 `mag_entrada_consignatario` + 重置该 key `fetch_state`，全量重采（ADR-2） | 实现者 / SRE | P1 | #3 后 |
| 5 | 前端 `argentina-data.ts` 新增 `magEntradaConsignatarioRows`；`ArgentinaLiveCattleSection` 列表卡 + 可选 Top-N 堆叠图 | 前端实现者 | P2 | 重采完成后 |
| 6 | 单测 `_parse_consignatario`（HTML fixture）+ 前端列表卡空态测试 | 测试（Tessa） | P2 | 与 #3/#5 并行 |
| 7 | 安全前瞻：`consignatario` 取值硬编码白名单；BASE_URL 改 https | 实现者 | P3 | 后续迭代 |

---

## 🛠️ 实施记录（2026-07-30 全部推进）

### P0 核实结论（已闭环）

- **真实参数名是 `LisConsignatario`**（表单 `<select name="LisConsignatario">`），不是 `consignatario`；通道为 **GET**（`?txtFecha=DD/MM/YYYY&LisConsignatario=<编码>`）。POST 反而丢失日期，GET 生效。
- **不存在"全部委托商"魔法值**：`consignatario=0`/`TODOS`/空 均回退 "SIN ESPECIFICAR"（0 行）。必须按委托商循环。
- **委托商共 45 个**（页面下拉项编码，如 445/32/15…），剔除 "0"。循环成本可控：~45 请求/日期。
- **MAG 数据整体停在 2025-08**（新鲜度审计已确认），故今天(2026-07-30)无行情，须回填历史日期才有数据。

### 后端改动（argentina_mag.py）

- 新增 `CONSIGNATARIOS` 清单（45 编码+名称）。
- 新增 `_collect_consignatario(session, src, date_str)`：循环 45 委托商，各发 GET，调用新增 `_parse_consignatario_totales` 提取报表 `Totales` 汇总行。
- `fetch_argentina_mag` 主循环对 `key=="mag_entrada_consignatario"` 走专用分支（零回归，其余 10 表不动）。
- 行结构：`{fecha, consignatario_code, consignatario_name, en_pie, muertos, caidos, total}`。

### 前端改动

- `argentina-data.ts`：新增 `magEntradaConsignatarioRows: TableRow[]`（加载 + 日期过滤）。
- `use-argentina-live-cattle-charts.ts`：新增 `magConsignatarioOption`（按委托商聚合 total 头数占比饼图）+ 接入 `chartCount`/返回值。
- `ArgentinaLiveCattleSection.vue`：新增卡片"MAG 按委托商入场分布"。

### 验证结果

- `_collect_consignatario(15/07/2025)` → **45 行真实汇总**（如 MENDIZABAL 493 头、AGUIRRE 234 头），`en_pie` 合计 13,655，`total` 合计 13,686。偶发超时致 44/45，重跑满 45。
- 表结构落地为 8 列（fecha/consignatario_code/consignatario_name/en_pie/muertos/caidos/total/row_hash）。
- 旧废表（1029 行 3 列）已 DROP，fetch_state 已重置。
- 2025-07 月回填进行中（后台）；vue-tsc 类型检查进行中（后台）。

### 待完成

- 历史大范围回填（2024-01 ~ 2025-08）后台执行中。
- 安全前瞻项（https / 白名单）未做。

---

## ⚠️ 待完善 / 已知局限

- **历史回填进行中**：MAG 数据至 2025-08，已启动后台回填（2025-07 验证 + 大范围 2024-01~2025-08）；完成前该面板仅含已回填日期的数据。
- **安全前瞻未做**：`consignatario` 取值已硬编码白名单（45 个，安全）；BASE_URL 仍为 http://（Cody #8），待改 https。
- **偶发超时**：单委托商偶发抓取超时（3 次重试仍失败则跳过该委托商当日），日采集幂等，次日重试；历史回填可接受 44/45。

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：ADR 评估报告（需求与目标 / 高层设计 / ADR-1~3 / 可运维性 / 测试策略 / 文档结构 / 风险与权衡），已亲读 `argentina_mag.py`(L108-116/274-297/358-477/545-621/623-668/784-833)、`argentina_collector.py`(L50)、`argentina-data.ts`(L77/367-368/517-522) 并核对 DB 实体。
- Cody（代码审查师）原始产出：根因 5 Why 链 + 审查发现表（8 项）+ 工作量 M + 改动文件清单 + 重采结论，已 grep 全仓确认无代码提供 `consignatario` 值并核对 DB 1029 行症状。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
