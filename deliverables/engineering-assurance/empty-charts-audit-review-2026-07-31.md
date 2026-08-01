# 空图表审计报告审查

**日期**：2026-07-31 **工作流**：工作流 1（综合代码审查） **参与成员**：Zhen（工程督导）· 独立审查（团队成员 Agent 不可用，基于 DB 直查 + 源码审查完成）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：原始报告的 24 个问题中，**约 15 个为误报**（因未考虑 7/31 分页修复），**约 6 个为真实问题**（COMTRADE 6 国数据缺失），**约 3 个为需确认项**（外部 API）
- **严重度分布**：🔴严重 0 项 / 🟠高 1 项（COMTRADE 18 图空白）/ 🟡中 1 项（外部 API 空态）/ 🟢低 1 项（SKIP_TABLES 设计确认）
- **阻塞 / 非阻塞**：非阻塞 — 所有问题为数据覆盖不足或 UI 体验改善，不涉及系统崩溃

---

## 🎯 核心结论卡片

| 项目       | 内容                                                       |
| ---------- | ---------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过                                              |
| 阻塞项数量 | 0                                                          |
| 关键行动项 | 3 条                                                       |
| 建议下一步 | 优先补充 COMTRADE 6 国数据或降级 UI，其次完善外部 API 空态 |

---

## 🔍 审查发现（按严重度排序）

### 1. 🟠高 — COMTRADE 6 国贸易数据空白（原始报告 #1-7）

**原始报告声称**：6 国（Mexico/Paraguay/Japan/Korea/South Africa/UK）COMTRADE 表 0 行，"reporter_name 字段值可能不匹配"

**审查验证**：

- ✅ 6 国确实 0 行 — 直接查询 `cattle_comtrade.db` 的 `comtrade_trade` 和 `comtrade_trade_by_partner` 表
- ✅ `reporter_name` 仅含 8 个值：EU27、乌拉圭、加拿大、巴西、新西兰、澳大利亚、美国、阿根廷
- ❌ **根因分析错误**：原始报告说"filter 值不匹配"，但实际是 **COMTRADE 爬虫从未采集这 6 国数据**
- 前端 `CROSS_SOURCE_FILTERS`（`src/utils/cattle-global/fetcher.ts` L120-220）中的过滤值（'墨西哥'、'日本'、'韩国'、'南非'、'英国'、'巴拉圭'）**是正确的**，只是 DB 中无匹配行

**影响范围**：

- 6 国 × 约 3 个贸易图表（进出口趋势 / 贸易伙伴 / 净贸易流）= **约 18 个图表空白**
- 原始报告只统计了 12 个，可能低估

**修正根因**：COMTRADE 爬虫未覆盖这 6 个国家，需扩展爬虫配置或使用替代数据源

---

### 2. 🟢 误报 — 分页截断（原始报告 2a #8-12）

**原始报告声称**：FAO 价格图（USA/Canada/Australia）和 PDSI 图因分页截断，数据不完整

**审查验证**：

- ❌ **全部误报**。7/31 分页修复（`_base_repositories.py` L747-756 的 `DATE_COLUMN_CANDIDATES` 链 + `fetcher.ts` 的 `effectiveMaxPages`）已解决此问题
- 具体验证：

| 图表               | 表名                   | 总行数 | pageSize | 需页数 | 加载行数 | 全量？ |
| ------------------ | ---------------------- | ------ | -------- | ------ | -------- | ------ |
| USA FAO 价格       | fao_prices (USA)       | 19,359 | 10,000   | 2      | 20,000   | ✅     |
| Canada FAO 价格    | fao_prices (Canada)    | 15,447 | 10,000   | 2      | 20,000   | ✅     |
| Australia FAO 价格 | fao_prices (Australia) | 10,580 | 10,000   | 2      | 20,000   | ✅     |
| PDSI               | us_pdsi_state          | 23,670 | 10,000   | 3      | 30,000   | ✅     |

- 后端 ORDER BY "year" DESC 确保最新数据优先加载
- 结论：**从报告中移除此部分**

---

### 3. 🟢 误报 — 大表采样覆盖率低（原始报告 2b #13-15）

**原始报告声称**：nass_cattle_data 采样拿到 1960 年代数据，euro_meat_prod 拿到 1964 年，mla_report6 拿到 2015 年

**审查验证**：

- ❌ **全部误报**。采样接口（`sample_data_handler.py`）复用 `query_table`，后者使用 `ORDER BY "year" DESC` / `ORDER BY "calendar_date" DESC`
- 实际行为验证：

| 表 | 采样行数 | ORDER BY | 实际拿到的数据 |
| --- | --- | --- | --- |
| nass_cattle_data (INVENTORY) | 161（全量） | "year" DESC | **2025 年**数据（非 1960s） |
| nass_cattle_data (SLAUGHTERED) | 2,000 | "year" DESC | **2026 年**数据在前 |
| euro_meat_prod | 500 | "year" DESC | **2026 年**数据在前 |
| mla_report6 | 100 | "calendar_date" DESC | **2026-06-30** 数据在前 |

- 采样拿到的是**最新数据**，不是最早数据
- 结论：**从报告中移除此部分**

---

### 4. 🟡中 — 外部 API 依赖空态（原始报告第三部分 #17-20）

**原始报告声称**：OECD-FAO、中国模型、期货、海运图表标记为"需确认"

**审查评估**：

- 这些图表依赖外部 API（OECD-FAO Agricultural Outlook、中国海关、CME 期货、波罗的海运价）
- 外部 API 不可控，确实可能出现空数据
- 当前前端是否有空态降级需进一步确认（检查相关组件 `v-if` / `v-else` / `Empty` 状态）
- 严重度保持 🟡中 — 非阻塞但影响用户体验

---

### 5. 🟢低 — SKIP_TABLES 设计确认（原始报告第四部分 #22-23）

**原始报告声称**：inac_weekly_slaughter_ovinos 被 SKIP 是设计决策

**审查验证**：

- ✅ 正确。`inac_weekly_slaughter_ovinos`（绵羊屠宰数据）与牛肉系统无关
- `fetcher.ts` L17-85 的 `SKIP_TABLES` 列表设计合理
- 结论：**从报告中移除此项**（非问题）

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 扩展 COMTRADE 爬虫覆盖 6 国（或接入替代数据源如 Japan e-Stat） | 后端开发 | P0 | 2-3 天 |
| 2 | 为 COMTRADE 6 国贸易图表添加空态 UI 降级（"数据暂不可用"） | 前端开发 | P1 | 0.5 天 |
| 3 | 检查外部 API 图表组件的空态/错误处理 | 前端开发 | P2 | 1 天 |

---

## ⚠️ 待完善 / 已知局限

- 本次审查基于 DB 直查 + 源码审查，未运行 E2E 测试验证前端实际渲染行为
- 外部 API 图表空态处理的具体代码路径未逐行审查（标记为需确认）
- 团队成员 Agent（code-reviewer/architect/testing-expert）不可用，缺少独立专业审查视角

---

## 📚 数据来源 & 成员产出索引

- 原始报告：`C:\Users\Scarcity\Desktop\Data-analysis\cattle-global-empty-charts-audit_20260731.md`
- DB 直查验证脚本：本次会话中的 Python SQLite 查询
- 源码审查文件：
  - `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py` L747-756（DATE_COLUMN_CANDIDATES + ORDER BY）
  - `src/utils/cattle-global/fetcher.ts` L120-220（CROSS_SOURCE_FILTERS）、L594-601（pageSize=10000）
  - `src/utils/cattle-global/country-aggregator-midstream.ts` L48-96（LARGE_TABLE_SAMPLE）
  - `backend/src/apps/crawler/cattle_global/application/handlers/sample_data_handler.py`（采样复用 query_table）
  - `backend/src/apps/crawler/cattle_global/api/sample_data.py`（采样 API）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。注意：本次因团队成员 Agent 不可用，由主理人独立完成 DB 直查 + 源码审查。
