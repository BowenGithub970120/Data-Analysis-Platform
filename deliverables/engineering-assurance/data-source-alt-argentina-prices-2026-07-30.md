# 阿根廷 Mercosur/国际价格表 · 替代数据源重建可行性研究

**日期**：2026-07-30 **工作流**：数据源重建可行性研究（方案 B 复活） **参与成员**：Rex（SRE 数据源调研）、Cody（代码侧评估）、主理人（编排+汇编）

---

## 📌 TL;DR（执行摘要）

- **结论**：上一轮判死的"实时更新不可行"限制**可解决**——两组价格系列（Mercosur 组、国际组）均有可用的替代公开数据源，整体重建可行性 **高**
- **外部源**：阿/巴/美/加/澳 均有高质量免费可程序化源；乌拉圭、巴拉圭需采集（无干净 API），巴拉圭为胴体重口径
- **代码侧**：最大坑不是"加条目"，而是**前端图表对原始西语列名 + `period` 列有硬契约**；adapter 需加"列名→契约名 + 合成 period"映射
- **严重度分布**：🔴严重 0 / 🟠高 0 / 🟡中 0 / 🟢低 0（纯调研，无代码变更）
- **阻塞 / 非阻塞**：非阻塞；进入实施前需用户拍板 3 个决策点

---

## 🎯 核心结论卡片

| 项目       | 内容                                           |
| ---------- | ---------------------------------------------- |
| 整体评级   | 🟢 可行（方案 B 复活成立）                     |
| 阻塞项数量 | 0                                              |
| 关键行动项 | 3 条（调研/评估完成，待用户拍板实施）          |
| 建议下一步 | 用户确认是否实施 + 选定 3 个决策点（见第五节） |

---

## 一、可行性结论（Rex · SRE）

两组价格系列**均可重建**，整体可行性高：

- **Mercosur 组**：阿根廷由 MAGyP 主工作簿（HTTP 200 存活）覆盖国内指标，**无缺口**；巴西（CEPEA）高把握；乌拉圭（ACG 周度）、巴拉圭（ARP 周报）需采集且巴拉圭为胴体重口径，中等把握。
- **国际组**：美国（USDA LMR JSON，含 Choice 等级，最匹配）、加拿大（StatsCan CSV，替代 CanFax 专有源）、澳大利亚（MLA API）均为高把握。

## 二、候选数据源清单（Rex · SRE）

### Mercosur 组

| 机构 | 国家 | URL/API | 频率 | 口径 | 仍更新 | 获取 | 可行性 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MAGyP 主工作簿 | 阿根廷 | Planilla_indicadores_bovinos（HTTP 200） | 月度 | 活重 US$/kg | 是 | 直接读 Excel | 高（无缺口） |
| CEPEA/ESALQ | 巴西 SP/MT/MS | cepea.org.br 指标页 | 日度→月均 | arroba→US$/kg 活重 | 是 | 抓取指标页/序列端点 | 高 |
| INAC/ACG | 乌拉圭 | inac.uy / ACG 周报经 Tridge | 周度→月均 | US$/kg 活重 | 是 | 采集/抓取 | 中 |
| ARP 肉类委员会 | 巴拉圭 | ARP 周报经 Tridge | 周度→月均 | US$/kg 胴体(al gancho) | 是 | 采集/抓取 | 中（需换算） |

### 国际组

| 机构 | 国家 | URL/API | 频率 | 口径 | 仍更新 | 获取 | 可行性 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| USDA LMR DataMart | 美国 | mpr.datamart.ams.usda.gov JSON | 月度 | US$/cwt live，含 Choice | 是 | 机器可读 JSON | 高（最匹配） |
| Statistics Canada | 加拿大 | statcan.gc.ca tbl 32-10-0077-01 CSV | 月度 | C$/cwt 活重 | 是 | 公开 CSV | 高（替代 CanFax） |
| MLA Statistics API | 澳大利亚 | mla.com.au/api | 周度→月均 | AUD¢/kg 活重 | 是 | 公开 REST | 高（需换汇） |

### 支撑源

- **FRED 汇率**：DEXBZUS / DEXCAUS / DEXUSAL（BRL/CAD/AUD→USD 月度均值）
- **AHDB 全球价**：交叉校验（网页图表，非机器可读）

## 三、代码重建路径（Cody · 代码审查师）

**核心结论**："只需在 DATA*SOURCES 加条目 + \_TABLES 注册 + 前端表名同步"是**不充分**的。前端 C5/C6 图表（`use-argentina-live-cattle-charts.ts` L336-391）对**原始西语列名**（`Argentina`、`Brasil - SP (San Pablo)`、`EE.UU / Novillo Choice` …）和 `period` 列有**硬契约**（`labelMap` 写死 + `!k.startsWith('normalized*')`过滤）。但当前 adapter 的`\_parse_excel`（`argentina_magyp.py`L267`\_clean_col_name`）会把列名 snake_case 化、把时间列产出为 `mes_anio/periodo`而非`period`，直接复用会让图表**静默变空（无报错）**。

### 推荐技术方案

1. **新建 `_v2` 活跃表**（如 `magyp_mercosur_price_v2` / `magyp_international_price_v2`），**保留原冻结表作历史**——规避 `fetch_state` 跳过陷阱（`completed=1` 会跳过同 key 新源）和 schema drift 静默丢列。
2. **adapter 加"列名→契约名映射 + 合成 period 列"**：为对比表维护一张完整列集映射（mercosur = Argentina/Brasil - SP (San Pablo)/Brasil - MT (Rondonópolis)/Brasil - MS (Três Lagoas)/Uruguay/Paraguay；international = EE.UU / Novillo Choice/EE.UU / Vaquillona Choice/Canadá / Novillo/Canadá / Vaquillona/Australia / Novillo (1)/Australia / Novillo (2)），并强制合成 `period`（YYYY-MM）。这是绕不开的关键改动。
3. **前端仅同步表名**（~5 行）：`argentina-data.ts` L311-315 改读 `_v2` 表名（含 L69-70 类型、L272-273 初始化、L470-476 日期过滤引用）；图表层 labelMap 因列名契约满足而**零改动**。
4. （可选）`data_cleaner.py` 把 `_v2` 表注册到 `clean_arg_magyp_columns`——Cody 复核前端已过滤 `normalized_`，注册安全（此前为冻结表移除注册属无害保守操作）。

### 关键风险点

- 🔴 **列名契约**：不还原西语列名 + period → C5/C6 静默空（最大坑）
- 🔴 **fetch_state 陷阱**：覆盖写法下旧 `completed=1` 跳过新源
- 🟠 **schema drift**：覆盖写法下新列名≠原表 → 新列数据静默丢失
- 🟠 **新源列名偏差**：公开源列名若与 MAGyP 原表不完全一致，对应图例静默消失 → 需显式映射表兜底
- 🟢 **normalized\_\* 重复图例**：已确认前端过滤，注册清洗安全（旧 note 过时）

## 四、推荐端到端重建路径（综合 Rex + Cody）

1. 阿根廷：直接读 MAGyP 主工作簿现存列
2. 巴西：CEPEA 抓取 → arroba÷15 → US$/kg
3. 美国：USDA LMR JSON（Choice, live basis）→ cwt→kg
4. 加拿大：StatsCan CSV → C$→US$（FRED）
5. 澳大利亚：MLA API（heavy steer）→ A$→US$（FRED）
6. 乌拉圭/巴拉圭：ACG/ARP 周报采集 → 月均；巴拉圭胴体÷dressing yield(≈0.55) 折算活重
7. 全程 FRED 月度汇率统一币种；AHDB 全球价交叉校验
8. 代码：新建 `_v2` 表 + adapter 列名映射 + 前端表名同步（~5 行）

## 五、关键决策点（待用户拍板）

| #   | 决策           | 选项                                    | 主理人建议                     |
| --- | -------------- | --------------------------------------- | ------------------------------ |
| D1  | 是否进入实施？ | 是 / 否（仅存档方案）                   | 建议是（可行性高）             |
| D2  | 表策略         | 新建 `_v2` + 保留历史（推荐）/ 覆盖原表 | 新建 `_v2`                     |
| D3  | 乌拉圭/巴拉圭  | 采集重建（接受中等偏差）/ 暂留缺口      | 采集重建（巴拉圭标注胴体换算） |

## 六、风险与权衡

- **口径**：巴拉圭 al gancho（胴体）需 ÷0.55 折算活重；美国 5-Area 可选 live/dressed
- **币种**：加元/澳元经 FRED 月度汇率换算，与价格同频对齐
- **等级**：加拿大 StatsCan 为屠宰牛均价（非特指 Choice），需文档标注差异
- **许可**：CEPEA CC BY-NC（非商业）；MLA API 署名不可转售；USDA/StatsCan/AHDB 限制最小；**避免 CanFax 专有源**
- **历史连续性**：ACG/ARP 回溯深度需确认能否覆盖 2025 以前

---

## ✅ 行动清单（按优先级排序）

| #   | 行动                                         | 负责角色    | 紧急度 | 预期完成   |
| --- | -------------------------------------------- | ----------- | ------ | ---------- |
| 1   | （已完成）确认替代源可用性与口径             | Rex         | ✅     | 2026-07-30 |
| 2   | （已完成）代码最小改动路径评估               | Cody        | ✅     | 2026-07-30 |
| 3   | 用户拍板 3 决策点（D1/D2/D3）→ 进入实施      | 用户/主理人 | P0     | 待定       |
| 4   | 实施：adapter 加源 + 列名映射 + 合成 period  | Cody        | P1     | 拍板后     |
| 5   | 实施：新建 `_v2` 表注册 + 前端表名同步(~5行) | Cody        | P1     | 拍板后     |
| 6   | 实施：汇率换算 + AHDB 交叉校验               | Rex/Cody    | P2     | 拍板后     |

---

## ⚠️ 待完善 / 已知局限

- 乌拉圭/巴拉圭无干净 API，需采集/抓取，且巴拉圭胴体换算有偏差
- 加拿大 StatsCan 为屠宰牛均价（非特指 Choice），与原式口径略有差异，需文档标注
- 历史连续性：ACG/ARP 回溯深度需确认能否覆盖 2025 以前
- 此为可行性研究，未做任何代码变更；实施需用户拍板决策点

---

## 📚 数据来源 & 成员产出索引

- **Rex（SRE）原始产出**：替代公开数据源可行性调研报告（候选源清单、重建可行性、风险）
- **Cody（代码审查师）原始产出**：代码改动路径评估（只读）——列名硬契约、推荐 `_v2` 方案、风险点
- **主理人**：汇编 + 综合端到端路径 + 决策点提炼

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
