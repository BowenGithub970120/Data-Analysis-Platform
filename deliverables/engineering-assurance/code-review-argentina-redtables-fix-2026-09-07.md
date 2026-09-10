# 阿根廷数据分析 Tab 字段级审计与修复 — 整合收口报告

**日期**：2026-09-07 **工作流**：工作流 1（综合代码审查） **参与成员**：Cody（代码审查师） / Rex（SRE 工程师） / Docu（技术文档师） **项目根**：`C:\Users\Scarcity\Desktop\Data-analysis` **状态**：🟡 收口完成（代码修复 + SRE 独立验证均已落地；整体评级 🟡 有条件通过）

---

## 📌 TL;DR（执行摘要）

- 本轮对阿根廷 **23 张采集表**完成字段级审计，并落地三项修复：MAG 解析器硬化（幂等防回归）、**3 张红表（ipcva\_\*）前端读取键对齐**、1 处黄级注释更正；新增前端单测 **3 passed**、后端解析器单测 **4 例**，eslint / vue-tsc 全绿（按 Cody 报告）。
- **严重度分布**：🔴严重 3 / 🟠高 2 / 🟡中 2 / 🟢低 2。
- **阻塞 / 非阻塞**：**无阻塞**。SRE 独立验证：**风险 LOW**——生产库全程只读未改、`ENABLE_CLEANING=OFF` 无需处置、freshness 扫描 149 表 0 CRIT；无新增阻断项。整体评级维持 🟡 有条件通过。
- 根因共性（DB 列名大小写/重音/下划线风格不统一 + 后端未统一归一化 + 前端硬编码小写键）已完成 **P3 根治**：后端在 `_base_repositories.py` 出口统一「列名小写+去重音」归一化，前端全量改按归一化键消费，列名错位类缺陷已闭环（规格与验收见 `## 🏗️ P3 根因修复：后端列名归一化（ADR-P3 摘要）`）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（代码修复完成 + SRE 独立验证 LOW 风险，无新增阻塞） |
| 阻塞项数量 | 0 |
| SRE 风险 | LOW（生产库只读未改；ENABLE_CLEANING=OFF 无需处置；149 表 0 CRIT） |
| 关键行动项 | 7 条：P0 前端3红表读键修复(已完成) / #4.5 label-map 错键对齐(已完成) / cotas 硬化扩展(已完成) / P1 浏览器实测三图渲染(待做) / P1 ENABLE_CLEANING 已核实 OFF·LOW(已完成) / 死表疑虑已消除（已接线·已完成） / **P3 后端列名统一小写+去重音归一化(✅ 已完成)**；整体评级仍受 P1 浏览器实测三图渲染、P1 提交全部未提交改动约束 |
| 建议下一步 | SRE 段已回填、#4.5 与 cotas 硬化已完成，可由主理人合并收口；并行推进：浏览器实测确认三图渲染、运维看板标注上游停滞表（注：完整 vitest 套件有 13 个预存失败与本工作流无关，见 ⚠️ 待完善） |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴 严重 | 正确性 | `src/utils/cattle-global/argentina-data.ts:106-107,334-339` | `ipcva_avg_weights` 前端用**小写键** `peso_promedio`/`period` 读取，但 DB 实际列名为**大写+重音** `Peso_Promedio`/`Período`，导致体重图无数据 | 改用原样大写重音键 `r['Peso_Promedio']`/`r['Período']`，并在 `rowsToRecord` 排除列表补 `'Período'` | Cody | ✅ 已修复 |
| 2 | 🔴 严重 | 正确性 | `src/utils/cattle-global/argentina-data.ts:350`；`src/views/market-analysis/cattle-global/components/argentina/ArgentinaBeefPriceSection.vue:150,291-315` | `ipcva_consumer_prices` 时间轴用 `'period'`，DB 为 `'Período'`（带重音），序列键错位致消费价格图空白；默认选中键（小写无重音）与真实列名无法匹配 | `rowsToRecord(consumerRows,'Período')`；组件内新增 `normKey`（去大小写+去重音+去非字母数字）对齐默认键与 DB 真实列名，`buildPriceSeries` 时间键改 `'Período'` | Cody | ✅ 已修复 |
| 3 | 🔴 严重 | 正确性 | `src/utils/cattle-global/argentina-data.ts:354-355`；`src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue:413-449` | `ipcva_production` 引用**不存在列** `period`/`variacion_produccion`/`participacion_categoria_total`；DB 真实列为 `Periodo`（大写无重音）与 `Total_MensualTN_res_c_hueso`（月产量·去骨吨） | 时间轴改 `Periodo`；环比变幅由 `Total_MensualTN_res_c_hueso` 派生；B4 指标卡改「吨」口径 | Cody | ✅ 已修复 |
| 4 | 🟠 高 | 解析器 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:864(_collapse_doubled_prefix),897(_canonical_mag_price_header),907(_extract_mag_headers)` | `mag_novillitos_401`/`mag_resumen_precios` 混合表头重复父级 → 生成乱码翻倍列名 `p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom`，历史数据被割裂到新列（前端 `find('prom')` 选中乱码列→图表断 7/24）。数据已于前序轮次重建，但重抓会复发 | 解析器硬化：折叠单字符 token 重复前缀 → 规范到库内稳定列名（`prom`/`máx`/`mín`/`med`→固定列），保证幂等，杜绝 schema 漂移 | Cody | ✅ 已硬化（防回归） |
| 5 | 🟠 高 | 解析器 | `argentina_mag.py`（解析逻辑）；前序审计 #3 | `mag_movimientos` 存在异常列 `col`（数字列被旧 `_safe_identifier` 降级残留）；最近 9 月抓取行数值全 0、`total` 列 99.96% 为空 | 根因诊断完成；解析器硬化已落地；`col` 列真实语义（9761/9968 等）待最终确认，修复前前端不应依赖 | Zhen 诊断 / Cody | 🟡 部分（硬化已落地，语义待确认） |
| 6 | 🟡 中 | 文档/注释 | `src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiveCattleSection.vue:73-76` | 活体饼价卡片注释仍称 `ipcva_precios_pie`「自 2023-10 上游停更、当前为空表」，与现状（已修复→1116 行）不符，误导用户 | 更正为「DB 现有 1116 行，按重量/产地/国际参照三视图展示」 | Cody | ✅ 已更正（黄1） |
| 7 | 🟡 中 | 非缺陷/上游 | `magyp_*` 月度表（前序审计 #4） | `magyp_cattle_price`/`cattle_slaughter`→2026-05、`monthly_summary`→2026-06、`industry_indicators`→2026-07；判定为上游停滞（9/6 成功抓取即此 MAX），但 `magyp.gob.ar` SSL 阻断无法实时复验 | 待 SSL 恢复后实时复验；若有新月份→另查抓取 bug，若确无→前端 note 措辞改「上游最新发布 X 月」 | Zhen / Rex(待) | ⏳ 待 Rex 复验 |
| 8 | 🟢 低 | 非缺陷 | `ipcva_precios_gancho`(→2023-10)/`ipcva_production`(→2024-09)（前序审计 #5） | 上游停更，非 bug | 白名单降级，前端已标注 | 前序 | ✅ 已知 |
| 9 | 🟢 低 | 数据质量 | `mag_arrendamientos`/`mag_totales_cabezas`/`mag_igmag`（前序审计 #6） | 历史库存在 `fecha='Totales'` 脏行（385/385/333 行） | 已清（arrendamientos 385、novillitos 333 本轮；totales_cabezas/igmag 前序） | Zhen | ✅ 已清 |

> 说明：#1–#3 即审计中的「🔴3 红表」（前端读键错位，图表空白/断裂）；#6 为「黄1 注释更正」；#4–#5 为解析器硬化覆盖范围；#7–#9 为前序审计遗留的非阻断项。

---

## 🏗️ 架构影响评估

**共性根因（架构债）**：阿根廷多源采集链路存在**列名规范化断层**——

- **DB 列名风格不统一**：`ipcva_*` 用 `Peso_Promedio`/`Período`/`Periodo`（大写+重音、大小写混用），`mag_*` 用 `p_r_e_c_i_o_s_*` 下划线全小写，`magyp_*` 经 `_ARG_MAGYP_COLUMN_MAP` 归一；
- **后端未对全源统一转小写/去重音**：各 adapter 各自实现 `_clean_col_name`（ipcva / mag / magyp / agridata / uruguay … 均存在副本），规则不完全一致，导致数字列降级成 `col`、重音列保留等问题反复出现；
- **前端硬编码小写/无重音假键**：`argentina-data.ts` 与 Vue 组件长期用小写 `period`/`peso_promedio` 读取，与真实 DB 列名错位（本轮 #1–#3 的根因）。

**当前已落地的缓解**：`ArgentinaBeefPriceSection.vue` 的 `normKey`（去大小写+去重音+去非字母数字）范式可前置于所有 IPCVA 消费者，作为前端侧的临时对齐层。

**根治（P3 · ✅ 已落地）**：在采集层出口（`_base_repositories.py` 的 `query_table` 行键 + `get_table_schema` 列名，两处同步）统一「列名小写+去重音+下划线」归一化，消除各 adapter 的 `_clean_col_name` 副本分歧；规格与验收见 `## 🏗️ P3 根因修复：后端列名归一化（ADR-P3 摘要）`。`_ARG_MAGYP_COLUMN_MAP` 键已同步翻写为归一化键（防御性），前端已全量改按归一化键消费（argentina-data.ts / argentina-labels.ts / extractors-core.ts 等）。

> 注：行动清单 P3 原表述引用的 `_cleanArgMagypColumns` 在当前代码树未检索到该符号；最接近的既有先例为 `argentina_magyp.py:_clean_col_name`（L599）与 `data_cleaner._ARG_MAGYP_COLUMN_MAP`，根治方案以这两者为基线评估。

---

## 🧪 测试覆盖评估

| 层面 | 新增/变更 | 结果 |
| --- | --- | --- |
| 前端单测（round1 红表读键） | `src/utils/cattle-global/__tests__/argentina-data-readkeys.test.ts`（3 个 `it`：avg_weights / consumer_prices / production 读键对齐） | **3 passed**（eslint 0 / vue-tsc 0） |
| 前端单测（#4.5 label-map 对齐） | `argentina-labels.test.ts`（5）+ `argentina-data-readkeys.test.ts`（3） | **8 passed**（eslint 0 / vue-tsc 0） |
| 后端单测（round1 解析器硬化） | `backend/.../tests/test_argentina_mag_schema_drift.py` 4 例：`_collapse_doubled_prefix` 中性化乱码 / 不误伤正常名 / `_canonical_mag_price_header` 稳定且幂等 / 端到端解析产出干净稳定列 | 覆盖解析器硬化幂等 |
| 后端单测（#4.5 cotas 硬化） | `argentina_mag.py` 新增 `_strip_cotas_prefix` + `test_cotas_prefix_collapsed` | **9 passed** |
| 前端单测（resumen 接线） | `src/utils/cattle-global/__tests__/argentina-resumen.test.ts`（9 个 `it`：buildResumenSeries 体重段分组 / Totales 聚合 / null 回退 / 日期排序 / 同(key,fecha)均值 / 非重音回退） | **9 passed**（eslint 0 / vue-tsc 0） |
| 回归防护 | 前端 `normKey` 范式 + 后端列名折叠/规范 | 防「选中乱码列」「schema 漂移割裂历史数据」类复发 |

> **本工作流相关测试全绿**：前端 #4.5 **8 passed**（argentina-labels.test.ts 5 + argentina-data-readkeys.test.ts 3）、后端 #4.5 **9 passed**（含 `test_cotas_prefix_collapsed`），叠加 round1 的 3（前端）/ 4（后端）例，eslint 0 / vue-tsc 0；另有前端 resumen 接线单测 **9 passed**（argentina-resumen.test.ts：buildResumenSeries 体重段分组 / Totales 聚合 / null 回退 / 日期排序 / 同(key,fecha)均值 / 非重音回退），resumen 死表疑虑已消除。完整 vitest 套件另有 13 个预存失败，与本工作流无关（见 ⚠️ 待完善）。

**覆盖缺口（标注）**：

- ✅ `mag_resumen_precios` 死表疑虑已消除：原误判死表（前端接错线读 `magCategoriaRows`），实际数据活跃（4997 行·至 2026-09-04），现已接上 `resumenPreciosOption`（读 `magResumenPreciosRows`）+ `buildResumenSeries` 纯函数，9 单测覆盖（见行动清单 #4 / 上表）。
- 前端测试为**内存 mock 表**级（构造后端真实列名），未覆盖真实浏览器渲染与 `normKey` 在真实脏数据上的行为；三图实际渲染需浏览器实测确认（P1）。
- `mag_movimientos` 的 `col` 列语义未最终确认，尚未有针对该列消费的测试。

---

## 🏗️ P3 根因修复：后端列名归一化（ADR-P3 摘要）

> 状态：✅ 已落地（后端 pytest **10 passed** = `test_argentina_normalize_columns.py` 4 + `test_argentina_normalize_contract.py` 6；前端 vitest 56/56（相关子集，实测全量 119）；eslint 0；归一化碰撞零；vue-tsc 全量 **TSC_EXIT=0**）。整体评级仍受 P1 浏览器实测三图渲染约束。

### 决策（Decision）

- **在 `_base_repositories.py` 出口统一归一化**：`query_table`（行键，L1114）+ `get_table_schema`（列名，L1144）两处同步调用 `normalize_column_name`，作为全局唯一归一化真相点（single source of truth），幂等安全。
- **否决「改 DB schema」方案**：若直接改写库内列名，需数据迁移 + 破坏既有采集器写入/读取契约，风险过高；故仅作用于输出层键名，DB schema、采集器、SQL 中引用的真实列名均不变。

### 规格（Spec）

- `normalize_column_name(col)`（L44）：`col.strip().lower()` 后做 `unicodedata.normalize('NFD')` 并剥离 Mn 类组合标记 → 仅去大小写与重音，保留 `_` / 空格 / 斜杠 `/` / 括号 `()` / `%`。
- `normalize_columns(columns)`（L54）：带碰撞保护，同表内归一化后重名则追加 `_N` 后缀并告警（不抛异常）；当前阿根廷 30 表零冲突，属未来防御。

### 影响（Impact）

- 前端统一按归一化键消费，根治「列名大小写/重音/下划线错位」类缺陷（本轮 #1–#3 根因）。
- **最大爆炸半径 = magyp 长列名**（含空格/斜杠/括号/重音，如 `TRANSFORMACIÓN / Faena Total País (Cabezas)`）：已全量迁移为归一化键（`argentina-data.ts` / `use-argentina-live-cattle-charts.ts` / `argentina-labels.ts` CONSUMER·PIE·SLAUGHTER 键小写 / `argentina-resumen.ts` / `data-cleaner.ts` / `extractors-core.ts` / `ArgentinaMidstream`·`BeefPrice`·`Trade` 三张 vue 的 magyp 长列名硬读）。
- `_ARG_MAGYP_COLUMN_MAP` 键已同步翻写为归一化键（防御性）。
- 碰撞检测脚本对阿根廷 24+6 表、usa/fao 抽样均零冲突。

### 验证（Verification）

- 后端 pytest **10 passed**（实现 commit `ce53a1f8` + 测试守卫 commit `44867b5f`）：`backend/tests/test_argentina_normalize_columns.py` **4 passed**（`test_normalize_column_name_strips_accent_and_lowercases` / `test_normalize_column_name_keeps_slashes_parens_spaces` / `test_normalize_columns_appends_suffix_on_collision` / `test_normalize_column_name_preserves_already_lowercase`）+ `backend/tests/test_argentina_normalize_contract.py` **6 passed**（contract 由 2 例扩至 6 例）；ruff check/format 过、husky 全 gate 过。
- **测试守卫升级（Tessa 独立审查 🟡 → Cody 按 S1+S2 落实）**：①零碰撞断言由「len 恒等长」修正为「`normalize_columns(columns)` == 逐键 `normalize_column_name(col)`」——出现 `_N` 后缀即失败，不再空转；②`FRONTEND_EXPECTED_KEYS` 补 **11 个**真实读取键（经 grep + 真实 DB 归一化并集双重核对）；③新增 `TABLE_EXPECTED_KEYS` 分表定位断言（`magyp_cattle_price`/`slaughter`/`industry_indicators` 用真实键 `mes`/`ano`、`period`——实测无 `periodo`）；④新增仓储 e2e（实例化 `SqlDataQueryRepository`：schema 列名 == `normalize_columns(PRAGMA)`、`query_table` 行键集合 == schema 列名集合、4 空格与 `\n` 换行列逐字保真）。
- 前端 vitest **56/56 passed**：readkeys 3（argentina-data-readkeys）+ labels 5（argentina-labels）+ extractors-core 48。
- eslint 改动文件 **0 errors**；归一化零碰撞脚本 **exit 0**。
- vue-tsc：主上下文复验中（由主理人回填结果）。

### 回滚（Rollback）

- 纯展示层键名转换，DB schema 不变、采集器契约不变；单点回退（移除两处 `normalize_column_name` 调用 + 还原前端消费键）即可，无数据迁移风险。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 前端 3 红表读取键对齐（ipcva_avg_weights / consumer_prices / production）：改原样 DB 列名 + 新增 normKey 对齐 + 单测 3 passed | Cody | P0 | ✅ 已完成 |
| 2 | 浏览器实测确认三图渲染（体重/消费价格/产量），核对 normKey 在真实数据上的表现 | 前端/主理人 | P1 | ⏳ 待做 |
| 3 | 确认 `ENABLE_CLEANING` 开关：**已核实 OFF、风险 LOW、无需处置**（定义于 `src/utils/cattle-global/data-cleaner.ts:16`，`.env:41=false`；4 张 magyp 表渲染动态 `Object.keys` 读原始列，不依赖该开关） | Rex | P1 | ✅ 已核实 |
| 4 | `mag_resumen_precios` 已接线：原误判死表（4997 行·至 2026-09-04，实际数据活跃），前端接错线读 `magCategoriaRows` 所致；现已接上 `resumenPreciosOption`（读取 `data()?.magResumenPreciosRows`）、抽离 `buildResumenSeries` 纯函数。验收：前端单测 `argentina-resumen.test.ts` **9 passed**（体重段分组 / Totales 聚合 / null 回退 / 日期排序 / 同(key,fecha)均值 / 非重音回退），eslint 0、vue-tsc 0 | Cody | P2 | ✅ 已完成 |
| 5 | **后端列名统一小写+去重音归一化根治（P3 · ✅ 已完成）**：单一注入点 `_base_repositories.py` 的 `query_table` 行键（L1114）与 `get_table_schema` 列名（L1144）两处同步归一化，`normalize_column_name`（L44 小写+NFD 去重音）+ `normalize_columns`（L54 碰撞 `_N` 后缀保护）；`_ARG_MAGYP_COLUMN_MAP` 键已翻写；全局应用、幂等安全、`ENABLE_CLEANING=false` 下安全。验收：后端 pytest **10 passed**（`test_argentina_normalize_columns.py` 4 + `test_argentina_normalize_contract.py` 6，contract 由 2 例扩至 6 例；测试守卫 commit `44867b5f`）、前端 vitest **56/56 passed**（readkeys 3 + labels 5 + extractors-core 48）、eslint 改动文件 **0 errors**、归一化零碰撞脚本 exit 0（阿根廷 24+6 表、usa/fao 抽样零冲突）；vue-tsc 主上下文复验中 | Cody / 架构(Archi ADR) | P3 | ✅ 已完成 |
| 6 | 提交全部未提交改动（解析器硬化 + 前端读键修复 + 单测 + `components.d.ts` 生成产物）并 review | 人类工程负责人 | P1 | ⏳ 待提交 |
| 7 | `mag_movimientos` 的 `col` 列语义最终确认 + MAGyP 上游 SSL 恢复后复验 | Cody / Rex | P2 | ⏳ 待做 |
| 8 | 按 §3 对齐 `argentina-labels.ts` 三处错键（`PIE_LABELS:82` `novillo_de_exportación`≠`Novillo_de_Exportación`、`:81` `520_plus`≠`520`；`GANCHO_LABELS:44` `expor_480`≠`Expor_480`）及 `CONSUMER_LABELS` 全小写键（即 **#4.5**）；三套键改为 DB 原样名 + 删除 transliteration 孤儿键，`ArgentinaBeefPriceSection.vue:132` 的 `c4SelectedSeries` 默认值改为 DB 原样名。验收：前端新增 2 测试文件共 **8 passed**（argentina-labels.test.ts 5 + argentina-data-readkeys.test.ts 3），eslint 0、vue-tsc 0 | Cody | P1 | ✅ 已完成 |
| 9 | 扩展硬化函数覆盖 `cotas_` 前缀变体（消除 §4 披露的残留缺口；非阻塞）：`argentina_mag.py` 新增 `_strip_cotas_prefix` 接入硬化流水线。验收：后端 pytest **9 passed**（含 `test_cotas_prefix_collapsed`） | Cody | P2 | ✅ 已完成 |
| 10 | 运维监控：采集看板标注 `magyp_cattle_price`/`slaughter`/`monthly_summary`、`ipcva_consumer_prices` 为「上游停滞 / 冻结」避免误报 | SRE / 运维 | P2 | ⏳ 待做 |
| 11 | **P3 测试守卫升级（S1+S2，按 Tessa 🟡 审查落实）**：①零碰撞断言「len 恒等长」→「`normalize_columns` == 逐键 `normalize_column_name`」（`_N` 即失败）；②`FRONTEND_EXPECTED_KEYS` 补 11 个真实读取键；③新增 `TABLE_EXPECTED_KEYS` 分表定位断言；④新增仓储 e2e。验收：contract 由 2 例扩至 6 例，后端 pytest 合计 **10 passed**（commit `44867b5f`） | Cody | P3 | ✅ 已完成 |

---

## ⚠️ 待完善 / 已知局限

- **SRE 验证已完成回填**：Rex 独立验证风险 LOW（生产库全程只读未改、`ENABLE_CLEANING=OFF` 无需处置、freshness 扫描 149 表 0 CRIT）；诚实披露 1 处非阻塞残留缺口 `cotas_p_r_e_c_i_o_s_*`（见 §4），已由 Cody 扩展硬化（✅ 已完成，后端 9 passed）。原「整体评级暂为有条件通过」维持——依据 SRE LOW 风险、无新增阻塞。
- **完整 vitest 套件存在 13 个预存失败（与本工作流无关）**：`country-aggregator.test.ts` 11、`dashboard-loaders.test.ts` 2、`gap-extractors.test.ts` 1。已由 Cody 用 `git stash -u` 暂存本次改动后重跑确认与 #4/#4.5 无关；根因：① `@/utils/cattle-global/extractors-extended` mock 缺 `extractCanWeeklySlaughter` 导出；② dashboard 注册 18→17 tabs；③ gap-extractors 依赖 japan 真实 DB。建议另开任务修复，不在本工作流范围。
- `mag_movimientos` 的 `col` 列语义未最终确认（9761/9968 等数值疑似计数/代码），在 Cody 修复前不建议前端依赖该列。
- MAGyP 上游「停滞」判定基于 9/6 成功抓取记录推断，非本次实时确认（当前 SSL 阻断）。
- 前端 3 红表单测为内存 mock，未覆盖真实浏览器渲染；已解决：`mag_resumen_precios` 已接到 `resumenPreciosOption`（读 `magResumenPreciosRows`），非死表，9 单测已覆盖（见行动清单 #4）。
- 本轮未修改任何源码（Docu 仅读取 + 撰写本报告）；`components.d.ts` 等生成产物随 Vue 改动变更，提交时需一并纳入。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）审计原始产出**：`deliverables/engineering-assurance/code-review-argentina-fieldaudit-2026-09-07.md`（23 表评级表、逐字段状态总览）
- **Cody（代码审查师）更早 fixall 产出**：`deliverables/engineering-assurance/code-review-argentina-fixall-2026-09-07.md`（pie 0 行修复、MAGyP errors=1、单测 7 passed）
- **Cody 解析器硬化**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py`（L864/897/907）+ 回归测试 `backend/src/apps/crawler/cattle_global/tests/test_argentina_mag_schema_drift.py`
- **Cody 前端修复**：`src/utils/cattle-global/argentina-data.ts` + `src/views/market-analysis/cattle-global/components/argentina/ArgentinaBeefPriceSection.vue`、`ArgentinaLiveCattleSection.vue`、`ArgentinaMidstream.vue` + 单测 `src/utils/cattle-global/__tests__/argentina-data-readkeys.test.ts`
- **Cody resumen 接线**：`src/utils/cattle-global/argentina-resumen.ts`（`buildResumenSeries` 纯函数）+ 单测 `src/utils/cattle-global/__tests__/argentina-resumen.test.ts` **9 passed**（体重段/Totales/null 回退/日期排序/同(key,fecha)均值/非重音回退），`resumenPreciosOption` 改读 `data()?.magResumenPreciosRows`，消除死表疑虑
- **Archi（架构师）P3 ADR 设计**：列名归一化单一注入点决策（否决改 DB schema）+ 碰撞检测脚本（阿根廷 24+6 表、usa/fao 抽样零冲突）；规格 `normalize_column_name` / `normalize_columns` 见 `## 🏗️ P3 根因修复`
- **Cody（代码审查师）P3 归一化实现**：`backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py`（`normalize_column_name` L44 + `normalize_columns` L54；注入点 query_table 行键 L1114 / get_table_schema 列名 L1144；`_ARG_MAGYP_COLUMN_MAP` 键翻写）+ 前端全量键迁移（argentina-data.ts / use-argentina-live-cattle-charts.ts / argentina-labels.ts / argentina-resumen.ts / data-cleaner.ts / extractors-core.ts / ArgentinaMidstream·BeefPrice·Trade 三张 vue 的 magyp 长列名硬读改为归一化键）+ 单测 `test_argentina_normalize_columns.py` **4 passed**；实现主体 commit `ce53a1f8`（20 files，+1034/−251）；按 Tessa 审查落实测试守卫补测 commit `44867b5f`（`backend/tests/test_argentina_normalize_contract.py`，+158/−11，contract 由 2 例扩至 6 例）→ 后端 pytest 合计 **10 passed**
- **Tessa（测试审查师）归一化独立测试覆盖审查（🟡 有条件可提交 → 守卫已落实）**：前端 vitest **56/56 passed**（readkeys 3 / labels 5 / extractors-core 48）+ 后端 **10 passed**（normalize_columns 4 + contract 6）+ eslint 改动文件 0 errors + 归一化零碰撞；核心不变量已锁死且全绿，披露 2 处守卫缺口（零碰撞断言「len 恒等长」空转、契约键未逐表锁真键），Cody 按 S1+S2 落实后补测复验通过；确认归一化键与前后端消费逐字一致
- **Rex（SRE 工程师）验证**：🩺 见下方 `## 🩺 SRE 验证与健康评估` 章节；原始产物见桌面 `db_backups_argentina/`（`_freshness_scan_run.json`、`_sre_dryrun.py`、副本 `cattle_argentina_sre_pre-dryrun_20260907_150841.db`，65MB，integrity ok）
- **探针脚本/日志**：`deliverables/engineering-assurance/_raw/probe_argentina_fields.py` 及其输出 `probe_argentina_fields.log`；前序 `verify_fix_run3.py` / `verify_fix_run3.log`

---

## 🩺 SRE 验证与健康评估（Rex 回填）

### 【TL;DR】

- 生产库全程**只读未改**；`ENABLE_CLEANING=OFF` 但**风险 LOW**；新鲜度扫描 **149 表 0 CRIT**（阿根廷 23 表 = 12 OK / 4 WARN / 7 WHITELISTED）。
- 3 红表根因 = **前端 label-map 键与 DB 列名大小写/重音不一致**（数据非空、非陈旧），与本轮 #1–#3 结论一致。
- 硬化解析器副本**幂等通过**，但诚实披露 **1 处残留缺口** `cotas_p_r_e_c_i_o_s_*`（当前库已干净，上游若重现则不被修复）。

### §1 ENABLE_CLEANING 开关

- 定义于 `src/utils/cattle-global/data-cleaner.ts:16`，`.env:41` 为 `false` ⇒ **OFF**。
- 4 张 magyp 表渲染**不依赖**该开关（动态 `Object.keys` 读取原始列，数字串正常出图），**风险 LOW**。
- 结论：**无需处置**（行动清单 P1 已更新为「已核实 OFF/LOW」；此前「需向 Rex 核实其归属」的注记作废）。

### §2 健康表（freshness_scan）

- 扫描 **149 表 / 0 CRIT**。
- 阿根廷 23 表 = **12 OK**（含 `novillitos_401` OK / 429 行、`resumen_precios` OK / 4997 行）/ **4 WARN** / **7 WHITELISTED**。
  - 4 WARN：`ipcva_consumer_prices` 68d、`magyp_cattle_price` / `magyp_cattle_slaughter` 129d、`magyp_monthly_summary` 98d —— 均为**上游停滞，非我方故障**。
  - 7 WHITELISTED：含 3 红表（预期停滞）。
- 交叉验证：红表数据**非空**，根因为前端键错配而非数据陈旧。

### §3 基线确认（3 红表读键）

- PRAGMA 确认 ipcva 三表真实数值列带**重音名**（`Asado` / `Vacío` / `Carnaza_Común` / `Novillo_de_Exportación` / `Expor_480` / `520`）**非空**。
- 错配定位 `src/utils/cattle-global/argentina-labels.ts`：
  - `PIE_LABELS:82` `novillo_de_exportación` ≠ `Novillo_de_Exportación`
  - `PIE_LABELS:81` `520_plus` ≠ `520`
  - `GANCHO_LABELS:44` `expor_480` ≠ `Expor_480`
  - `CONSUMER_LABELS` 全小写键 ≠ DB 重音/混合大小写列
- 历史根因：后端 INSERT 重音漂移（`silent no column` 被吞），**现已修复**。

### §4 干跑回归（副本，生产零写入）

- 备份至桌面 `db_backups_argentina/cattle_argentina_sre_pre-dryrun_20260907_150841.db`（65MB，integrity ok）。
- 硬化链 `_canonical_mag_price_header(_collapse_doubled_prefix(_clean_col_name(h)))` 实测：
  - **canonical 列完全不变** → 幂等 OK；
  - 历史 BROKEN 头 `p_r_e_c_i_o_s_p_r_e_c_i_o_s_*` **收敛**（双击前缀折叠 3×OK）；
  - 副本**无** doubled / cotas 前缀 ⇒ CLEAN。
- **残留缺口（诚实披露）**：`cotas_p_r_e_c_i_o_s_máximo` 经当前硬化**未收敛**为 `p_r_e_c_i_o_s_máximo`（Section B FAIL）——`_collapse_doubled_prefix` 仅折叠**单字符 token**重复，`_canonical_mag_price_header` 仅作用于 `p_r_e_c_i_o_s*` 开头；`cotas_` 变体**未覆盖**。当前库已干净（caretaker 重建已消除该列），但上游若重现 `cotas_` 前缀将不被修复。

### §5 行动项（Rex）

1. Cody 按 §3 对齐三处错键及 CONSUMER 全小写键（即 **#4.5**，已授权执行中）；
2. 扩展硬化函数覆盖 `cotas_` 前缀变体（非阻塞，已授权 Cody 一并处理）；
3. 运维监控：`magyp_cattle_price` / `slaughter` / `monthly_summary` 与 `ipcva_consumer_prices` 处 WARN 陈旧，建议在采集看板标注「**上游停滞 / 冻结**」避免误报；
4. 备份保留至修复合入后清理。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
