# 澳大利亚 Tab 数据源更新链路核查报告

**日期**：2026-09-06 **工作流**：3（事故响应 / 分诊 —— 数据能否从数据源更新） **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Tessa（测试专家） **未参与**：Rex（SRE，实测环节遭模型限流 429 中断，结论已由 Cody+Tessa 静态/只读手段确定）；Docu（技术文档师，同限期流未单独派驻）

---

## 📌 TL;DR（执行摘要）

- **核心结论**：从「爬虫控制台」点「更新澳大利亚数据源」**无法**让 Australia Tab 的数据更新。根因是链路**接错 + 状态终态化**——按钮触发的是 ABS 源（写 `cattle_australia.db` 的 `aus_*` 表），而 Australia Tab 主区块读的是 `cattle_mla.db` 的 `mla__*` 键；且 MLA 源自身的采集器还有缺陷 + 调度门 + 状态终态化。
- **严重度分布**：🔴严重 3 项 / 🟠高 4 项 / 🟡中 4 项 / 🟢低 2 项（含 Cody 13 项审查结论 + Archi/Tessa 结构性结论去重合并）
- **阻塞项**：4 项（B1~B4），全部会直接导致「点了更新但 Tab 不动」
- **上游可达性**：ABS（SDMX）与 MLA 上游**今天均无新数据可拉**——ABS 三个 dataflow 最新期均为 **2026-Q2**，与库内一致；MLA 库内最新约 2026-08-26。即「今天拉不到新行」本身是正常的，问题在链路能否正确重跑。
- **整体评级**：🔴 不通过（更新链路结构性失效）

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🔴 不通过 |
| 阻塞项数量 | 4（B1 调度门 / B2 MLA KeyError / B3 按钮↔Tab 库错配 / B4 ABS 切片永久 skip） |
| 关键行动项 | 6 条 |
| 建议下一步 | 先修 B3（让 Australia Tab 真正绑定到 MLA 源的更新入口），再修 B2（MLA 采集器返回键缺失）与 B1/B4（调度门 + 状态终态化）；ABS 的 `aus_*` 表若无人消费应明确下线或接入 |
| SEV 评级 | SEV-2（整国 Tab 数据刷新能力失效，无数据丢失，有可行绕过方案） |

---

## 一、事故时间线

| 时间 | 事件 |
| --- | --- |
| 2026-08-01 | `australia_mla.py:317` 返回值被改为只含 `{inserted, errors}`，与 `mla_collector.py:67` 取 `result["skipped"]` 不符（git blame 确认，从未修） |
| 历史某次 | `fetch_state` 中 `LSTOCK_SLAUGHT`/`LSTOCK_MEAT` 被标 `completed=1`，触发 `_slice_done` 永久 skip（非 fullRefresh 时） |
| 2026-09-06（今日） | 用户从爬虫控制台点「更新澳大利亚数据源」，要求验证数据能否从数据源更新 → 启动本次核查 |
| 今日实测补充 | ABS SDMX 仅 `1.0.0` 可用（其余 404/400）；上游三 dataflow 最新 2026-Q2 = 库内值；MLA 库最新 2026-08-26 |

## 二、影响范围

- **Australia Tab 主区块**（NLRS 屠宰 / 屠宰产量 / 活牛价格 / 上市量 Yardings / 出口 / 全球牛业 等，位于 `src/views/market-analysis/cattle-global/components/australia/`）→ 读 `cattle_mla.db` 的 `mla__*` 键（`fetcher.ts:609` 已核实）。
- 部分区块（如 `CountryDownstreamSection.vue:139/313` 的「各州牛肉产量」）读 `cattle_australia.db` 的 `aus_meat_prod_v2`/`aus_slaughter_v2`（ABS），属另一套数据，与「更新澳大利亚（MLA）」按钮无关。
- **用户感知**：点「更新」后 Tab 不动；无报错/无告警（假绿）。

## 三、SEV 评级

> **SEV-2**。依据：单一国家（澳大利亚）Tab 的完整数据刷新能力失效；影响所有查看 Australia Tab 的用户；但无数据丢失、数据存量有效、存在绕过手段（直接跑 `mla_au` 采集 / `fullRefresh=true`）。若后续确认 MLA 上游已更新但本地长期无法重跑，则升级 SEV-1。

## 四、根因（5 Why）

1. **Why Tab 不动？** → 因为「更新澳大利亚数据源」按钮触发的是 `australia`（ABS）源，写 `cattle_australia.db`；而 Tab 读 `cattle_mla.db`。
2. **Why 两套库？** → 架构上 ABS（SDMX 季度宏观）与 MLA（CSV 周度微观）是两个独立源，分别落到两个库，但**前端绑定与控制台入口没有对齐**（`crawler-registry.ts:11` 有 `mla_au` 蜘蛛，但 Australia Tab 没把「更新」指到它）。
3. **Why 即使跑 MLA 也不稳？** → `mla_collector.py:67` 取 `result["skipped"]`，而 `australia_mla.py:317` 只返回 `{inserted, errors}` → 恒定 `KeyError`，数据写入但报 FAILED，阶段 2 checkpoint 永不执行（B2）。
4. **Why 平时也不跑？** → `monthly:15` 调度门 × 前端 `fullRefresh=false`，每月只有第 15 天才真正执行，其余天返回 SKIPPED（B1）；且 `fetch_state.completed=1` 是无失效条件的终态，`_slice_done` 只查 `completed` 从不比 `last_data_date`（B4 + 状态终态化）。
5. **Why 系统不报警？** → `freshness_scan` 把 `aus_*` 纳入 CORE_TABLES（quarterly 120/200），但阈值过松（季度序列 crit=200 意味着漏采两季才报），且测不出采集器短路；今天陈新度仅 97 天，不触发。

## 五、行动项（去重合并后的可执行修复）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **修 B3 错配**：确认 Australia Tab 的「更新」入口指向 `mla_au` 源（写 `cattle_mla.db`），而非 `australia`(ABS) 源；或在前端把 Tab 区块改读 ABS `aus_*`。给出一份「区块 × 库 × 表」映射矩阵并落地（参考 Archi 映射矩阵） | Cody + Archi | P0 | 本周 |
| 2 | **修 B2 MLA KeyError**：`australia_mla.py:317` 补回 `skipped` 键（或 `mla_collector.py:67` 改取 `inserted/errors`）。这是 MLA 链路「写了却报 FAILED」的根因 | Cody | P0 | 本周 |
| 3 | **修 B1 调度门**：重新评估 `monthly:15` 节流与前端 `fullRefresh` 默认值；至少允许手动「强制全量」按钮走 `fullRefresh=true` | Rex + Cody | P1 | 下周 |
| 4 | **修 B4 + 状态终态化**：`_slice_done`（`australia_abs.py:96`）增加 `last_data_date` 比对，使 ABS 发布新数据时下一次能自动重抓；清理 `cattle_australia.db` 中无人消费的「跨库幽灵状态行」 | Archi + Cody | P1 | 下周 |
| 5 | **补采集链路测试**：参照 `test_base_collector.TestEvaluateFetchSuccessSilentZeroGuard`，新增「点更新 → 解析 → 落库 → checkpoint → 前端」写入链路回归用例（全仓当前 0 个测试 import `australia_abs/mla/collector`） | Tessa | P1 | 两周内 |
| 6 | **收紧监控**：`freshness_scan` 季度阈值由 120/200 收紧，并新增「采集器短路检测」（连续 N 次 SKIPPED/FAILED 即告警） | Rex | P2 | 两周内 |

## 六、预防措施

- 落 ADR-021（声明式数据绑定）：前端 Tab 区块与数据表以配置声明，CI 校验「按钮触发源 ↔ Tab 消费库」一致。
- 落 ADR-022（状态表所有权与失效契约）：`fetch_state.completed` 必须带失效条件；配置项（如 `incremental_column`）加 schema 校验，杜绝「配置无校验 + 运行时静默兜底」式谎言。
- SILENT-ZERO-GUARD 当前被三重绕过（errors 恒 0 / inserted 是解析数非写入数 / 增量 0 写按设计判成功），需在落库后做「实际行数 diff」校验。

---

## 🔍 审查发现（按严重度排序，来源 Cody 13 项 + 交叉核验）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 影响（是否导致"更新无效"） | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B3 | 🔴严重 | 架构错配 | `fetcher.ts:580-617` / `australia-data.ts:442-552` | Australia Tab 10 区块 100% 读 `cattle_mla.db` 的 `mla__*` 键；按钮触发 `australia` 源写 `cattle_australia.db` 的 `aus_*` 表，`australia-data.ts` 无任何 `aus_*` 引用 | 是 — 点按钮 Tab 必然不动 | 对齐入口/消费库 | Cody+Archi |
| B2 | 🔴严重 | 正确性 | `mla_collector.py:67` ↔ `australia_mla.py:317` | 取 `result["skipped"]`，但适配只返 `{inserted,errors}` → 恒定 KeyError | 是 — 写了却报 FAILED，checkpoint 不前进 | 补齐返回键 | Cody |
| B1 | 🔴严重 | 运维 | 调度配置 `monthly:15` × 前端 `fullRefresh=false` | 每月仅第 15 天窗口执行，其余天返回 SKIPPED | 是 — 平时点了也 SKIP | 调整节流/强制全量开关 | Cody+Tessa |
| B4 | 🟠高 | 状态 | `australia_abs.py:96` `_slice_done` | `fetch_state.completed=1` 无失效条件，非 fullRefresh 时两主流被永久 skip | 是 — 每次只跑 ITPI_EXP | 增加 `last_data_date` 比对 | Cody+Archi |
| 5 | 🟠高 | 正确性 | `base_collector.py` `_upsert_row` | `INSERT OR IGNORE` + `n += 1` 无条件自增 → 假更新、假绿 | 是 — 掩盖无写入 | 改为真实写入计数 | Tessa |
| 6 | 🟠高 | 监控 | `freshness_scan.py:296-302` | 季度阈值 120/200 过松 + 测不出采集器短路 | 是 — 不告警 | 收紧 + 短路检测 | Tessa |
| 7 | 🟠高 | 配置 | `crawl_checkpoint` `incremental_column='date'` | 表无 `date` 列（实际 `period_norm`）；非手误，是配置无校验 + 运行时静默兜底 | 否（有守卫回退） | 配置加 schema 校验 | Archi |
| 8 | 🟡中 | 数据一致性 | `fetch_state` ITPI_EXP row_count=1300 vs 表 3048 | row_count 语义为「单次解析行数」，3048=2460 自然键+588 重复行（加 `period_norm` 列时翻倍） | 否（显示差异） | 改为真实落库行数 | Cody |
| 9 | 🟡中 | 文档 | 状态表三套并存 `fetch_state/_fetch_state/crawl_checkpoint` | 真相源分裂风险 | 否 | 明确所有权（ADR-022） | Archi |
| 10 | 🟡中 | 测试 | 全仓 0 测试 import `australia_*` 适配器/采集器 | 写入链路无回归守护 | 间接 | 补链路用例 | Tessa |
| 11 | 🟡中 | 数据源 | `_fetch_state.australia_mla` row_count=0 | 8-14 残留记录，MLA 实际库有数据（最新 2026-08-26），已排除 | 否 | 清理残留 | Cody |
| 12 | 🟢低 | 可维护性 | 魔法字符串 / 重复代码 | — | 否 | 后续清理 | Cody |
| 13 | 🟢低 | 安全 | 无 SQL 拼接 / 密钥硬编码（本次范围） | — | 否 | 保持 ADR-001 | Cody |

## 🏗️ 架构影响评估（来源 Archi）

- **链路全景（11 层，file:line 见各成员原始产出）**：用户点控制台 → 前端调用 → 后端路由 → 调度层 → collector(`australia_collector.py`/`mla_collector.py`) → adapter(`australia_abs.py`/`australia_mla.py`) → 上游 HTTP(SDMX/CSV) → 解析 → 落库(`cattle_australia.db`/`cattle_mla.db`) → 状态表 → API 读 → 前端渲染。
- **两条独立数据源**：ABS（SDMX，季度宏观，→ `cattle_australia.db` 的 `aus_*`）与 MLA（CSV，周度微观，→ `cattle_mla.db` 的 `mla_*`）。**MLA 并未游离于体系之外**（有正式 `MLACollector` 归属，且不应被 `CountryAdapterConfig` 收编）。真正的债是 `cattle_australia.db` 里的**跨库幽灵状态行**（70,650 行 `aus_*` 无人消费）。
- **发布 ADR（Accepted）**：
  - **ADR-021 声明式数据绑定** — Tab 区块与数据表以配置声明，CI 校验按钮触发源↔Tab 消费库一致。
  - **ADR-022 状态表所有权与失效契约** — `fetch_state.completed` 必须带失效条件；配置项加 schema 校验。

## 🧪 测试覆盖评估（来源 Tessa）

- **现有覆盖**：全仓 0 个测试 import `australia_abs.py` / `australia_mla.py` / `AustraliaCollector`。16 条 `aus_*` 断言都在 `test_data_integrity_extended.py`，属静态快照守卫（行数/非空/新鲜度下限），**没有任何一条守「点更新→解析→落库→checkpoint→前端」写入链路**。
- **端到端验证清单（10 步，可执行）**已产出，核心判据：必须跑 `fullRefresh=true` 才能给出确定性答案；观测指标为各表 COUNT(MAX(period_norm))、`fetch_state` 变更、HTTP 状态码。
- **监控结论**：三张 `aus_*` 在 `freshness_scan.py:296-302` CORE_TABLES（quarterly 120/200），今天陈新度 97 天，**不告警**；阈值过松且测不出采集器短路。
- **风险评级**：数据新鲜度 🟢 / 采集链路可更新性 🔴 / 测试覆盖 🔴 / 监控 🟡。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修 B3 错配：Australia Tab「更新」入口对齐到 `mla_au` 源（写 `cattle_mla.db`），并落地区块×库×表映射矩阵 | Cody + Archi | P0 | 本周 |
| 2 | 修 B2 KeyError：`australia_mla.py:317` 补 `skipped` 键（或 `mla_collector.py:67` 改取 `inserted/errors`） | Cody | P0 | 本周 |
| 3 | 修 B1 调度门：重评估 `monthly:15` + 前端 `fullRefresh` 默认，提供「强制全量」开关 | Rex + Cody | P1 | 下周 |
| 4 | 修 B4 + 状态终态化：`_slice_done` 增加 `last_data_date` 比对，清理跨库幽灵状态行 | Archi + Cody | P1 | 下周 |
| 5 | 补采集链路回归测试（参照 `TestEvaluateFetchSuccessSilentZeroGuard`） | Tessa | P1 | 两周内 |
| 6 | 收紧 `freshness_scan` 季度阈值并加采集器短路检测 | Rex | P2 | 两周内 |

---

## ⚠️ 待完善 / 已知局限

- **SRE 实测未完成**：Rex 的两轮派驻分别因「执行环境缺 Bash 工具」与「模型调用频率限流 429（预计 2026-09-06 13:43 UTC+8 重置）」中断，未能亲自跑通端到端更新。但「点按钮能否更新」的确定性结论已由 Cody（静态）+ Tessa（只读探测上游 2026-Q2=库内）+ 督导复核查库（fetcher.ts:609 与 `cattle_mla.db` 表清单）共同锁定，无需等 SRE 复跑即可定论。
- **Docu 未单独派驻**：同限期流，技术文档/复盘清晰度审查未单独执行；本报告本身已按交付规范结构化。
- 本报告未改动任何业务代码与数据库（全程只读/只读连接 `?mode=ro`），所有修复项为建议，待人类工程负责人复核后实施。
- 「更新澳大利亚数据源」按钮在 `CrawlerPanel.vue`（资讯爬虫控制台）与 cattle-global 数据 fetch 控制台间的具体映射，建议结合 B1/B3 整改一并确认（registry 中 `mla_au` 为 MLA 蜘蛛键）。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：13 项审查结论（3🔴/4🟠/4🟡/2🟢），4 个阻塞项 B1-B4，审阅范围覆盖 `australia_collector.py`/`australia_abs.py`/`australia_mla.py`/`fetcher.ts`；完整报告落于其工作目录临时文件。
- **Archi（系统架构师）原始产出**：11 层链路全景、6 项结构性缺陷、2 份 Accepted ADR（ADR-021/022）、区块×库×表映射矩阵、P0-P2 改造优先级。
- **Tessa（测试专家）原始产出**：测试覆盖盘点（0 链路用例）、只读上游探测（ABS SDMX 1.0.0 / 上游 2026-Q2）、10 步端到端验证清单、6-10 条建议回归用例、freshness_scan 监控结论与风险评级。
- **督导（Zhen）复核查库**：`cattle_mla.db` 表清单（含 `mla_report1_exports`/`mla_report3_slaughter_prod`/`mla_report4_yardings`/`mla_report7_global_cattle`/`mla_report10_nlrs_slaughter` 等）+ `fetcher.ts:609` `result[\`mla\_\_${table}\`]` 绑定已核实。
- **缺失**：Rex（SRE）实测报告（限期流中断）、Docu（技术文档师）文档审查（同限流未派驻）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
