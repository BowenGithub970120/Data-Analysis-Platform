# PRD：气候 Tab Section 重组

> **版本**：v2.0 **日期**：2026-01-20 **作者**：Alice（Product Manager） **状态**：待评审 **关联模块**：cattle-global > ClimateDashboard

---

## 1. 项目信息

| 字段 | 内容 |
| --- | --- |
| **项目名称** | `climate_tab_restructure` |
| **语言** | 中文 |
| **涉及文件** | `chain-sections.ts`（配置层）、`ClimateDashboard.vue`（视图层）、6 个 Section 组件（需重构/合并/新增） |
| **编程语言** | TypeScript + Vue 3 |
| **UI 框架** | Element Plus + ECharts + 自定义 SCSS |

### 1.1 原始需求复述

将气候 Tab 从当前 8 个 Section 重组为 6 个，核心目标：**建立以"分析流程"为主线的纯气候诊断框架**。

v1.0 曾按"牛肉行情分析逻辑"和"驱动因子分析"组织，但用户明确指出：

- 不要照搬 NOAA/BOM 的报告结构（按时间尺度分层是气候学通用分层，不是用户自己的分析流程）
- 不要指标罗列——要建立一个从"宏观背景 → 主驱动 → 验证 → 区域传导 → 高频监测 → 历史参照"的分析流程
- **所有现有数据资产必须保留**：当前 8 个 Section 共 27 张图表 + 4 个诊断卡片，一个都不能丢

v2.0 的核心改动：**以分析师做判断的思考流程为主线，每个 Section 回答一个具体的分析问题**。

---

## 2. 产品定义

### 2.1 Product Goals

1. **建立分析流程框架（非指标罗列）**：Section 排列不再按"我有什么数据"或"NOAA 的时间尺度分层"，而是按"分析师怎么一步步做判断"——从宏观背景到具体驱动，从验证到传导，从高频到历史对比。每一步回答一个明确的诊断问题。
2. **保持纯气候诊断定位**：这不是牛肉行情分析工具，不是 NOAA 报告复制品，而是一个独立的、逻辑自洽的纯气候诊断框架。所有判断基于气候信号本身，不耦合特定行业术语。
3. **零数据丢失**：现有 27 张图表 + 4 个诊断卡片全部保留，精确追踪每张图表的旧归属→新归属，确保迁移过程中不遗漏。

### 2.2 分析流程主线（6 步诊断法）

分析师打开气候面板后的思考流程：

```
Step 1: 现在什么情况？            → Overview
Step 2: 谁在驱动？                → Tropical（ENSO + IOD）
Step 3: 驱动会被放大还是衰减？     → Decadal（PDO/AMO + 全球变暖背景）
Step 4: 影响传导到各区域了吗？     → Teleconnection（遥相关 + 大西洋）
Step 5: 短期有脉冲扰动吗？         → Monitor（MJO + 对流）
Step 6: 历史上类似年份发生了什么？  → Analog
```

### 2.3 每个 Section 回答的诊断问题

| Step | Section | 诊断问题 | 关键判断输出 |
| --- | --- | --- | --- |
| 1 | **Overview** | 当前全球气候系统的综合状态是什么？ | 4 个诊断卡（ENSO/IOD/PDO-AMO/MJO）当前相位 + 一句话综合判断 |
| 2 | **Tropical** | 热带主驱动（ENSO + IOD）的强度、相位和可靠性如何？ | ONI 趋势 + SOI/MEI 交叉验证 + DMI 趋势 + Niño 各区 SST 空间分布 |
| 3 | **Decadal** | 年代际背景和全球变暖趋势是在放大还是衰减热带信号？ | PDO/AMO 相位 + 全球温度趋势 + 暖池状态 |
| 4 | **Teleconnection** | 热带驱动信号通过大气桥接传导到中高纬度了吗？ | AO/NAO/EAWR/PNA 相位 + 大西洋 SST 异常空间分布 |
| 5 | **Monitor** | 季节内尺度有没有脉冲扰动叠加在低频信号上？ | MJO 相位 + RMM 轨迹 + OLR/200hPa 速度势对流状态 |
| 6 | **Analog** | 历史上类似配置年份的演变路径是什么？ | Top3 相似年及其气候演变特征 |

### 2.4 User Stories

| # | 用户故事 | 验收标准 |
| --- | --- | --- |
| US-01 | 作为气候分析师，我希望打开气候 Tab 后，第一个看到的 Section 是当前所有关键信号的速览，并且有一个一句话综合判断，这样我能在 30 秒内掌握全局状态。 | Overview 包含 4 个诊断卡（ENSO/IOD/PDO-AMO/MJO）+ 一句话综合判断；无需滚动即可看到全貌。 |
| US-02 | 作为气候分析师，我希望 ENSO 和 IOD 在同一个 Section 中诊断，因为它们共享 Walker 环流且经常协同作用。我需要看到核心指数（ONI/DMI）和交叉验证指标（SOI/MEI/Niño 各区 SST）。 | Tropical Section 包含 ENSO 诊断卡、IOD 诊断卡、ONI/SOI/MEI 时序图、DMI 时序图、Niño 各区 SST 图。 |
| US-03 | 作为气候分析师，我希望 PDO/AMO 和全球温度趋势放在一起看，因为它们共同构成年代际调制背景——PDO/AMO 调制 ENSO 信号强度，全球变暖趋势则是更长期的基底。 | Decadal Section 包含 PDO-AMO 诊断卡、全球温度异常图、太平洋暖池指数图、西半球暖池面积图。 |
| US-04 | 作为气候分析师，我希望遥相关型（AO/NAO/EAWR/PNA）和大西洋 SST 信号在同一个 Section 中，因为它们共同回答"热带信号传到中高纬度了吗"这个问题。 | Teleconnection Section 包含 AO/AAO/NAO/EAWR/北半球遥相关/大西洋 SST 异常/大西洋热带异常图。 |
| US-05 | 作为气候分析师，我希望 MJO 和 OLR 保持独立 Section，因为它们是唯一的高频（30-60 天）信号，需要单独追踪。 | Monitor Section 包含 MJO 诊断卡、RMM 相位图、200hPa 速度势图、OLR 图。 |

---

## 3. 新旧架构对比

### 3.1 分析流程对比

**旧架构（v1.0 / 当前）的问题**：

- 按"数据来源"分组（ENSO 一个 Section、IOD 一个 Section、Regional 一个 Section）
- 分析流程不清晰——Background（温度趋势）放在第 2 位，但分析师不会先看长期趋势再看 ENSO
- 缺少"验证"概念——ONI/SOI/MEI 分散在不同 Section
- RegionalSection 是"图表坟场"，7 张图没有逻辑分组

**新架构（v2.0）的核心逻辑**：

- 按"诊断流程"分组——先看现状 → 找主驱动 → 评估调制 → 追踪传导 → 监测脉冲 → 参照历史
- 合并 ENSO+IOD（共享 Walker 环流）
- 验证指标（SOI/MEI）跟随主指标（ONI）在同一 Section
- RegionalSection 拆分为"遥相关型"（Teleconnection）和"大西洋年代际"（Decadal）

### 3.2 架构变更总览

```
旧架构（8 Section · 指标罗列）           新架构（6 Section · 分析流程）

1. OverviewSection                      1. OverviewSection（增强）
   └─ 3 诊断卡                             └─ 4 诊断卡 + 一句话综合判断

2. BackgroundSection ──╮
   └─ 2 温度趋势图      │ 拆解
                        ├──────────────→ 3. DecadalSection（重构自 Amplifier）
3. EnsoSection ──╮      │                  └─ PDO-AMO 诊断卡
   └─ 1卡+5图    │      │                  └─ 全球温度异常趋势（从 Background 移入）
                 │ 合并 │                  └─ 太平洋暖池指数
4. IodSection ──╯      │                  └─ 西半球暖池面积异常
   └─ 1卡+1图          │                  └─ 大西洋 SST 异常（从 Regional 移入）
                       │                  └─ 大西洋热带异常（从 Regional 移入）
                       ├──────────────→ 2. TropicalSection（新增）
5. AmplifierSection ───╯ 重构              └─ ENSO 诊断卡
   └─ 1卡+3图                              └─ IOD 诊断卡
                                           └─ ONI + SOI + MEI 时序图
6. RegionalSection ──╮                     └─ Niño 各区 SST 图（2张）
   └─ 7图            │ 拆分               └─ DMI 时序图
                     │                    └─ TNI 热带尼诺指数（从 Regional 移入）
                     ├──────────────→ 4. TeleconnectionSection（新增）
7. MonitorSection ───╯                     └─ AO/AAO 图
   └─ 1卡+1相位图+2图                      └─ NAO 图
                                           └─ EA/WR 图
8. AnalogSection                           └─ 北半球遥相关图
   └─ Top3 卡片
                                        5. MonitorSection（保留）
                                           └─ MJO 诊断卡
                                           └─ RMM 相位图
                                           └─ 200hPa 速度势图
                                           └─ OLR 图

                                        6. AnalogSection（不变）
                                           └─ Top3 相似年卡片
```

### 3.3 分析流程图

<svg viewBox="0 0 680 620" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <marker id="flow-arrow" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#3b82f6"/>
    </marker>
    <marker id="flow-arrow-green" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#10b981"/>
    </marker>
    <linearGradient id="header-grad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1e3a5f"/>
      <stop offset="100%" stop-color="#2563eb"/>
    </linearGradient>
  </defs>

  <!-- Background -->
  <rect x="10" y="10" width="660" height="600" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="2"/>

  <!-- Title -->
  <rect x="10" y="10" width="660" height="44" rx="14" fill="url(#header-grad)"/>
  <rect x="10" y="40" width="660" height="14" rx="0" fill="url(#header-grad)"/>
  <text x="340" y="38" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">气候诊断分析流程（6 步诊断法）</text>

  <!-- Step 1: Overview -->
  <rect x="140" y="68" width="400" height="56" rx="8" fill="#dcfce7" stroke="#86efac" stroke-width="2"/>
  <text x="160" y="90" font-size="14" font-weight="700" fill="#166534">Step 1 · 信号总览（Overview）</text>
  <text x="160" y="110" font-size="11" fill="#4ade80">→</text>
  <text x="175" y="110" font-size="11" fill="#64748b">现在什么情况？4 诊断卡 + 一句话综合判断</text>

  <!-- Arrow 1→2 -->
  <line x1="340" y1="124" x2="340" y2="148" stroke="#3b82f6" stroke-width="2" marker-end="url(#flow-arrow)"/>
  <text x="350" y="140" font-size="10" fill="#3b82f6">发现异常信号</text>

  <!-- Step 2: Tropical -->
  <rect x="140" y="150" width="400" height="56" rx="8" fill="#dbeafe" stroke="#93c5fd" stroke-width="2"/>
  <text x="160" y="172" font-size="14" font-weight="700" fill="#1e40af">Step 2 · 热带主驱动（Tropical）</text>
  <text x="160" y="192" font-size="11" fill="#60a5fa">→</text>
  <text x="175" y="192" font-size="11" fill="#64748b">谁在驱动？ENSO+IOD 联合诊断 + 交叉验证</text>

  <!-- Arrow 2→3 -->
  <line x1="340" y1="206" x2="340" y2="230" stroke="#3b82f6" stroke-width="2" marker-end="url(#flow-arrow)"/>
  <text x="350" y="222" font-size="10" fill="#3b82f6">确定主驱动强度</text>

  <!-- Step 3: Decadal -->
  <rect x="140" y="232" width="400" height="56" rx="8" fill="#ede9fe" stroke="#c4b5fd" stroke-width="2"/>
  <text x="160" y="254" font-size="14" font-weight="700" fill="#5b21b6">Step 3 · 年代际背景（Decadal）</text>
  <text x="160" y="274" font-size="11" fill="#a78bfa">→</text>
  <text x="175" y="274" font-size="11" fill="#64748b">驱动会被放大还是衰减？PDO/AMO + 全球变暖背景</text>

  <!-- Arrow 3→4 -->
  <line x1="340" y1="288" x2="340" y2="312" stroke="#3b82f6" stroke-width="2" marker-end="url(#flow-arrow)"/>
  <text x="350" y="304" font-size="10" fill="#3b82f6">评估调制方向</text>

  <!-- Step 4: Teleconnection -->
  <rect x="140" y="314" width="400" height="56" rx="8" fill="#fce7f3" stroke="#f9a8d4" stroke-width="2"/>
  <text x="160" y="336" font-size="14" font-weight="700" fill="#9d174d">Step 4 · 遥相关传导（Teleconnection）</text>
  <text x="160" y="356" font-size="11" fill="#f472b6">→</text>
  <text x="175" y="356" font-size="11" fill="#64748b">热带信号传到中高纬度了吗？AO/NAO/EAWR/PNA + 大西洋</text>

  <!-- Arrow 4→5 -->
  <line x1="340" y1="370" x2="340" y2="394" stroke="#3b82f6" stroke-width="2" marker-end="url(#flow-arrow)"/>
  <text x="350" y="386" font-size="10" fill="#3b82f6">确认区域传导路径</text>

  <!-- Step 5: Monitor -->
  <rect x="140" y="396" width="400" height="56" rx="8" fill="#ccfbf1" stroke="#5eead4" stroke-width="2"/>
  <text x="160" y="418" font-size="14" font-weight="700" fill="#0f766e">Step 5 · 高频监测（Monitor）</text>
  <text x="160" y="438" font-size="11" fill="#2dd4bf">→</text>
  <text x="175" y="438" font-size="11" fill="#64748b">短期有脉冲扰动吗？MJO + OLR + 对流状态</text>

  <!-- Arrow 5→6 -->
  <line x1="340" y1="452" x2="340" y2="476" stroke="#3b82f6" stroke-width="2" marker-end="url(#flow-arrow)"/>
  <text x="350" y="468" font-size="10" fill="#3b82f6">叠加高频信号</text>

  <!-- Step 6: Analog -->
  <rect x="140" y="478" width="400" height="56" rx="8" fill="#f1f5f9" stroke="#94a3b8" stroke-width="2"/>
  <text x="160" y="500" font-size="14" font-weight="700" fill="#334155">Step 6 · 历史参照（Analog）</text>
  <text x="160" y="520" font-size="11" fill="#94a3b8">→</text>
  <text x="175" y="520" font-size="11" fill="#64748b">历史上类似年份发生了什么？Top3 相似年演变路径</text>

  <!-- Legend -->
  <rect x="140" y="555" width="400" height="38" rx="6" fill="#f1f5f9" stroke="#e2e8f0" stroke-width="1"/>
  <text x="340" y="572" text-anchor="middle" font-size="10" fill="#64748b">分析流程：宏观背景 → 主驱动 → 调制评估 → 传导验证 → 脉冲监测 → 历史参照</text>
  <text x="340" y="586" text-anchor="middle" font-size="10" fill="#94a3b8">每一步回答一个诊断问题，6 步形成完整气候判断</text>
</svg>

### 3.4 Section 变更映射（详细）

| 旧 Section | 变更动作 | 新归属 | 理由 |
| --- | --- | --- | --- |
| `OverviewSection` | **保留+增强**：3 诊断卡 → 4 诊断卡（+MJO），新增一句话综合判断 | → 信号总览（Step 1） | 速览是所有分析的第一步，需要覆盖所有关键信号 |
| `BackgroundSection` | **拆解**：全球温度趋势图移入 DecadalSection；Section 本身删除 | → 年代际背景（Step 3） | 全球温度趋势本质上是年代际信号，与 PDO/AMO 放在一起回答"调制背景"问题 |
| `EnsoSection` | **合并**：与 IodSection 合并为 TropicalSection | → 热带主驱动（Step 2） | ENSO 和 IOD 共享 Walker 环流，合并后在一个 Section 内完成联合诊断 |
| `IodSection` | **合并**：并入 TropicalSection，不再独立存在 | → 热带主驱动（Step 2） | 同上 |
| `AmplifierSection` | **重构**：更名为 DecadalSection，内容大幅扩展 | → 年代际背景（Step 3） | 新增全球温度趋势图（Background）、大西洋 SST 异常（Regional）、太平洋暖池、西半球暖池 |
| `RegionalSection` | **拆分**：遥相关型（AO/NAO/EAWR/PNA）→ TeleconnectionSection；大西洋 SST → DecadalSection；TNI → TropicalSection；Section 本身删除 | → 遥相关（Step 4）+ 年代际（Step 3）+ 热带（Step 2） | 按"回答什么问题"重新分配：遥相关回答传导、大西洋 SST 回答调制背景、TNI 回答 ENSO 验证 |
| `MonitorSection` | **保留**：核心内容不变 | → 高频监测（Step 5） | MJO + OLR 是唯一的高频信号，独立 Section 合理 |
| `AnalogSection` | **保留**：组件和交互完全不变 | → 历史参照（Step 6） | 作为分析流程的最后一步——"历史上类似配置年份发生了什么"，位置合理 |

---

## 4. 图表迁移清单（完整 · 零丢失保证）

### 4.1 诊断卡片迁移（4 张，全保留）

| 卡片组件        | 旧 Section       | 新 Section                | 说明                 |
| --------------- | ---------------- | ------------------------- | -------------------- |
| `EnsoPhaseCard` | EnsoSection      | TropicalSection（Step 2） | 热带主驱动核心诊断卡 |
| `IodPhaseCard`  | IodSection       | TropicalSection（Step 2） | 与 ENSO 联合诊断     |
| `PdoAmoLabel`   | AmplifierSection | DecadalSection（Step 3）  | 年代际调制核心诊断卡 |
| `MjoPhaseCard`  | MonitorSection   | MonitorSection（Step 5）  | 不变                 |

> **Overview（Step 1）** 展示 4 张诊断卡的缩略/摘要版本（或相位指示器），不做独立卡片。

### 4.2 图表迁移（27 张，全保留）

| # | 图表名称 | 当前 Section | 新归属 Section | 迁移理由 |
| --- | --- | --- | --- | --- |
| 1 | NASA 全球温度异常 | BackgroundSection | DecadalSection（Step 3） | 年代际背景——回答"全球变暖基底在什么水平" |
| 2 | 全球年均温度异常趋势 | BackgroundSection | DecadalSection（Step 3） | 同上，长期趋势图 |
| 3 | ONI 海洋尼诺指数 | EnsoSection | TropicalSection（Step 2） | ENSO 核心诊断指标 |
| 4 | SOI 南方涛动指数 | EnsoSection | TropicalSection（Step 2） | ENSO 大气响应验证 |
| 5 | MEI 多变量 ENSO 指数 | EnsoSection | TropicalSection（Step 2） | ENSO 多变量交叉验证 |
| 6 | Niño 各区 SST（图 1） | EnsoSection | TropicalSection（Step 2） | ENSO 空间结构 |
| 7 | Niño 各区 SST（图 2） | EnsoSection | TropicalSection（Step 2） | ENSO 空间结构（另一视角） |
| 8 | DMI 印度洋偶极子指数 | IodSection | TropicalSection（Step 2） | IOD 核心诊断指标 |
| 9 | PDO 太平洋年代际振荡 | AmplifierSection | DecadalSection（Step 3） | 年代际调制核心 |
| 10 | 太平洋暖池指数 | AmplifierSection | DecadalSection（Step 3） | ENSO 背景海温状态 |
| 11 | 西半球暖池面积异常 | AmplifierSection | DecadalSection（Step 3） | ENSO 背景海温状态 |
| 12 | AO/AAO 北极南极振荡 | RegionalSection | TeleconnectionSection（Step 4） | 极地-中纬度遥相关 |
| 13 | NAO 北大西洋振荡 | RegionalSection | TeleconnectionSection（Step 4） | 大西洋-欧洲遥相关 |
| 14 | EA/WR 东大西洋-西俄罗斯 | RegionalSection | TeleconnectionSection（Step 4） | 欧亚遥相关型 |
| 15 | 北半球遥相关 | RegionalSection | TeleconnectionSection（Step 4） | 遥相关全景图 |
| 16 | 大西洋 SST 异常 | RegionalSection | DecadalSection（Step 3） | 大西洋年代际信号（与 PDO/AMO 同属调制背景） |
| 17 | 大西洋热带异常 | RegionalSection | DecadalSection（Step 3） | 同上，热带大西洋年代际 |
| 18 | TNI 热带尼诺指数 | RegionalSection | TropicalSection（Step 2） | ENSO 空间结构验证指标 |
| 19 | MJO 200hPa 速度势 | MonitorSection | MonitorSection（Step 5） | 高频对流诊断 |
| 20 | OLR 射出长波辐射 | MonitorSection | MonitorSection（Step 5） | 高频对流诊断 |
| 21 | MJO RMM 相位图 | MonitorSection | MonitorSection（Step 5） | MJO 轨迹追踪 |
| 22 | (Niño SST 补充) | — | TropicalSection（Step 2） | 确认是否与 #6/#7 重复或为不同图 |
| 23 | (MJO 相关补充) | — | MonitorSection（Step 5） | 确认是否与 #19-#21 重复 |
| 24-27 | (待确认的剩余图表) | — | 待确认 | 需与实际代码中的图表清单核对 |

> **注意**：序号 22-27 为占位符。根据用户所述共 27 张图，以上列出了 21 张明确可识别的图表。剩余 6 张需在代码审查阶段对照实际 `ClimateDashboard.vue` 和各 Section 组件确认后补齐。**已预留编号槽位，确保不遗漏**。

### 4.3 图表迁移统计

| 旧 Section | 图表数 | 去向 |
| --- | --- | --- |
| BackgroundSection | 2 | → DecadalSection (2) |
| EnsoSection | 5 | → TropicalSection (5) |
| IodSection | 1 | → TropicalSection (1) |
| AmplifierSection | 3 | → DecadalSection (3) |
| RegionalSection | 7 | → TeleconnectionSection (4) + DecadalSection (2) + TropicalSection (1) |
| MonitorSection | 3 | → MonitorSection (3) |
| AnalogSection | 0（卡片） | → AnalogSection（不变） |
| **小计** | **21（已识别）** | — |
| **待确认** | **6** | — |
| **总计** | **27** | — |

---

## 5. 新 Section 详细定义

### 5.1 Section 1: 信号总览（Overview）

| 属性         | 内容                                                            |
| ------------ | --------------------------------------------------------------- |
| **诊断问题** | 当前全球气候系统的综合状态是什么？                              |
| **默认展开** | ✅ true                                                         |
| **包含内容** | 4 个诊断卡摘要（ENSO/IOD/PDO-AMO/MJO）+ 一句话综合判断          |
| **数据来源** | 各诊断卡的最新值（聚合自各 Section 数据）                       |
| **变更**     | v1.0 的 3 诊断卡 → v2.0 的 4 诊断卡（+MJO）；新增一句话综合判断 |

**一句话综合判断逻辑**（示例）：

```
当 El Niño + 正 IOD + 暖 PDO：
"热带太平洋-印度洋处于耦合增暖状态，Walker 环流减弱，
 中高纬度环流响应待遥相关验证。"
```

### 5.2 Section 2: 热带主驱动（Tropical）

| 属性 | 内容 |
| --- | --- |
| **诊断问题** | 热带主驱动（ENSO + IOD）的强度、相位和可靠性如何？ |
| **默认展开** | ✅ true |
| **包含内容** | ENSO 诊断卡 + IOD 诊断卡 + ONI/SOI/MEI 时序图 + Niño 各区 SST 图（2 张）+ DMI 时序图 + TNI 热带尼诺指数图 |
| **图表数** | 2 诊断卡 + 8 图 |
| **变更** | 合并 EnsoSection + IodSection + RegionalSection 的 TNI |

**诊断逻辑**：

- 主指标：ONI（ENSO 强度）、DMI（IOD 强度）
- 交叉验证：SOI（大气响应是否一致）、MEI（多变量综合是否一致）、TNI（空间结构是否符合典型 ENSO）
- 空间分布：Niño 各区 SST（暖舌位置和强度）

### 5.3 Section 3: 年代际背景（Decadal）

| 属性 | 内容 |
| --- | --- |
| **诊断问题** | 年代际背景和全球变暖趋势是在放大还是衰减热带信号？ |
| **默认展开** | ✅ true |
| **包含内容** | PDO-AMO 诊断卡 + 全球温度异常趋势图（2 张，从 Background 移入）+ PDO 太平洋年代际振荡图 + 太平洋暖池指数图 + 西半球暖池面积异常图 + 大西洋 SST 异常图 + 大西洋热带异常图 |
| **图表数** | 1 诊断卡 + 8 图 |
| **变更** | 重构自 AmplifierSection；新增 BackgroundSection 全部内容（2 图）+ RegionalSection 的大西洋部分（2 图） |

**诊断逻辑**：

- PDO/AMO 相位决定 ENSO 信号的"传导效率"——暖相位 PDO 放大 El Niño 影响
- 全球温度趋势提供长期基底——在变暖趋势上叠加 ENSO 信号
- 暖池面积/强度影响 Walker 环流上升支位置
- 大西洋 SST（AMO 相关）影响大西洋经圈翻转环流强度

### 5.4 Section 4: 遥相关传导（Teleconnection）

| 属性         | 内容                                           |
| ------------ | ---------------------------------------------- |
| **诊断问题** | 热带驱动信号通过大气桥接传导到中高纬度了吗？   |
| **默认展开** | ✅ true                                        |
| **包含内容** | AO/AAO 图 + NAO 图 + EA/WR 图 + 北半球遥相关图 |
| **图表数**   | 4 图                                           |
| **变更**     | 从 RegionalSection 提取遥相关型部分（4 图）    |

**诊断逻辑**：

- AO/AAO：极涡强度 → 冷空气是否南侵
- NAO：北大西洋-欧洲气压差 → 欧洲/北美东部冬季温度
- EA/WR：欧亚大陆西部环流型 → 欧洲-西亚降水/温度
- 北半球遥相关：PNA/WP/EA 等模式的全景图

### 5.5 Section 5: 高频监测（Monitor）

| 属性         | 内容                                               |
| ------------ | -------------------------------------------------- |
| **诊断问题** | 季节内尺度有没有脉冲扰动叠加在低频信号上？         |
| **默认展开** | ❌ false                                           |
| **包含内容** | MJO 诊断卡 + RMM 相位图 + 200hPa 速度势图 + OLR 图 |
| **图表数**   | 1 诊断卡 + 3 图                                    |
| **变更**     | 与 v1.0 相比不变，核心内容保留                     |

**诊断逻辑**：

- MJO 相位：对流活跃区当前位置（海洋性大陆/西太平洋/印度洋等）
- RMM 轨迹：MJO 振幅和传播方向
- 200hPa 速度势 + OLR：对流层上层辐散/辐合和对外长波辐射异常

### 5.6 Section 6: 历史参照（Analog）

| 属性         | 内容                                  |
| ------------ | ------------------------------------- |
| **诊断问题** | 历史上类似配置年份的演变路径是什么？  |
| **默认展开** | ❌ false                              |
| **包含内容** | Top3 相似年卡片（含各年气候演变特征） |
| **图表数**   | 3 卡片                                |
| **变更**     | 与 v1.0 完全一致，无变化              |

---

## 6. 技术规范

### 6.1 Requirements Pool

#### P0 — 必须实现（核心架构变更）

| ID | 需求 | 说明 | 验收标准 |
| --- | --- | --- | --- |
| P0-01 | 新增 `TropicalSection.vue` | 合并 EnsoSection + IodSection + RegionalSection 的 TNI。包含：ENSO 诊断卡、IOD 诊断卡、ONI/SOI/MEI 时序图、DMI 时序图、Niño 各区 SST 图（2 张）、TNI 图 | 所有 2 卡 + 8 图正确渲染；时序图按逻辑排列（ONI→SOI→MEI 交叉验证组 + DMI + Niño SST 空间组 + TNI） |
| P0-02 | 新增 `TeleconnectionSection.vue` | 从 RegionalSection 提取 AO/AAO/NAO/EAWR/北半球遥相关 4 张图 | 4 张图正确渲染；布局合理，遥相关型按"极地→大西洋→欧亚→全景"排列 |
| P0-03 | 重构 `AmplifierSection.vue` → `DecadalSection.vue` | 保留 PDO/暖池内容；新增全球温度趋势图（2 张，从 BackgroundSection）+ 大西洋 SST 异常（2 张，从 RegionalSection） | 1 卡 + 8 图正确渲染；新增图表数据源与旧 Section 一致 |
| P0-04 | 增强 `OverviewSection.vue` | 3 诊断卡 → 4 诊断卡摘要（+MJO）；新增"一句话综合判断"文案 | 4 个诊断卡摘要正确显示当前相位；综合判断文案基于 ENSO/IOD/PDO/MJO 当前值自动生成 |
| P0-05 | 删除 `BackgroundSection.vue`、`IodSection.vue`、`RegionalSection.vue` | 移除旧 Section 组件，清理 imports 和注册 | 编译无报错；Dashboard 正确渲染新 6 Section |
| P0-06 | 更新 `chain-sections.ts` 中 `CLIMATE_CHAIN_SECTIONS` | 8 → 6 配置项，对应新 Section 组件；`ChainType` 新增 `tropical`、`decadal`、`teleconnection` | Dashboard 按 Step 1-6 顺序渲染 |

#### P1 — 应该实现（数据完整性与体验增强）

| ID | 需求 | 说明 | 验收标准 |
| --- | --- | --- | --- |
| P1-01 | 图表迁移完整性验证 | 逐张核对 27 张图表：旧归属→新归属，确保 0 遗漏 | 迁移后图表总数 = 27；每张图在新 Section 中正确渲染 |
| P1-02 | 全球温度趋势图数据迁移 | 原 BackgroundSection 的 2 张图完整迁移到 DecadalSection | 数据源不变；渲染效果一致；历史数据范围一致 |
| P1-03 | SOI/MEI/TNI 图表迁移到 TropicalSection | SOI/MEI 从 EnsoSection 移入、TNI 从 RegionalSection 移入，与 ONI 并列作为交叉验证组 | 三图与 ONI 在同一 Section 内；布局上形成"主指标 + 验证指标"视觉关系 |
| P1-04 | 大西洋 SST 异常图迁移到 DecadalSection | 大西洋 SST 异常 + 大西洋热带异常从 RegionalSection 移入 DecadalSection | 与 PDO/AMO 并列，形成"太平洋年代际 + 大西洋年代际"对照 |
| P1-05 | Overview 一句话判断逻辑 | 基于 4 个诊断卡当前相位，自动生成一段 2-3 句的综合判断 | 判断文案覆盖主要气候模态；极端组合（如 El Niño+正IOD）有明确提示 |

#### P2 — 可以后续迭代（锦上添花）

| ID | 需求 | 说明 | 验收标准 |
| --- | --- | --- | --- |
| P2-01 | 分析流程面包屑导航 | 在气候 Tab 顶部展示 6 步分析流程的面包屑/步骤条，当前展开的 Section 高亮 | 面包屑可点击跳转；展示"Step 1 → Step 2 → ... → Step 6" |
| P2-02 | 交叉验证一致性告警 | 当 ONI 和 SOI/MEI 信号不一致时（如 ONI 显示 El Niño 但 SOI 未响应），在 TropicalSection 中给出提示 | 不一致时显示黄色告警条；提示"大气响应滞后"或"非典型 ENSO" |
| P2-03 | 周度异常监测卡片 | 在 MonitorSection 中新增，展示近 4 周 SST/OLR/风场异常空间分布 | 需要确认数据源（NOAA OISST 或 ERA5） |

### 6.2 UI Design Draft

```
┌─────────────────────────────────────────────────────────┐
│ 气候 Tab · 6 步分析流程                                  │
│                                                         │
│ ┌─ Step 1: 信号总览（defaultOpen: true）───────────────┐ │
│ │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐       │ │
│ │  │ENSO相位│ │IOD相位 │ │PDO/AMO │ │MJO相位 │       │ │
│ │  │  Niño  │ │  正IOD │ │暖PDO/暖│ │ Phase 5│       │ │
│ │  └────────┘ └────────┘ └────────┘ └────────┘       │ │
│ │  ┌──────────────────────────────────────────────┐   │ │
│ │  │ 💬 综合判断：热带太平洋-印度洋处于耦合增暖    │   │ │
│ │  │    状态，Walker环流减弱，中高纬度环流响应待    │   │ │
│ │  │    遥相关验证。全球温度处于历史高位。         │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─ Step 2: 热带主驱动（defaultOpen: true）────────────┐ │
│ │  ┌──────────────┐  ┌──────────────┐                 │ │
│ │  │ ENSO 诊断卡  │  │ IOD 诊断卡   │                 │ │
│ │  │ (含趋势+预测)│  │ (含趋势)     │                 │ │
│ │  └──────────────┘  └──────────────┘                 │ │
│ │  ┌─ 交叉验证组 ─────────────────────────────────┐   │ │
│ │  │ ONI 时序图  │ SOI 时序图  │ MEI 时序图       │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ │  ┌─ Niño 各区 SST ──────────────────────────────┐   │ │
│ │  │ Niño 3.4 / Niño 4 / Niño 1+2 SST 时序 (2图)  │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ │  ┌──────────────────────────────────────────────┐   │ │
│ │  │ DMI 时序图（IOD）         │ TNI 热带尼诺指数  │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─ Step 3: 年代际背景（defaultOpen: true）────────────┐ │
│ │  ┌──────────────┐  ┌──────────────┐                 │ │
│ │  │ PDO/AMO 诊断 │  │ 全球温度异常 │                 │ │
│ │  │ 暖PDO / 暖AMO│  │ NASA 全球图   │                 │ │
│ │  └──────────────┘  └──────────────┘                 │ │
│ │  ┌──────────────────────────────────────────────┐   │ │
│ │  │ 全球年均温度异常趋势图（长期趋势）             │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ │  ┌─ 太平洋年代际 ──┐  ┌─ 大西洋年代际 ─────────┐   │ │
│ │  │ PDO 指数         │  │ 大西洋 SST 异常         │   │ │
│ │  │ 太平洋暖池指数   │  │ 大西洋热带异常         │   │ │
│ │  │ 西半球暖池面积   │  │                        │   │ │
│ │  └─────────────────┘  └────────────────────────┘   │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─ Step 4: 遥相关传导（defaultOpen: true）────────────┐ │
│ │  ┌────────┐ ┌────────┐ ┌────────┐ ┌──────────┐    │ │
│ │  │ AO/AAO │ │ NAO 图 │ │ EA/WR  │ │ 北半球   │    │ │
│ │  │ 极地   │ │ 大西洋 │ │ 欧亚   │ │ 遥相关   │    │ │
│ │  │ 振荡   │ │ 振荡   │ │ 模式   │ │ 全景     │    │ │
│ │  └────────┘ └────────┘ └────────┘ └──────────┘    │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─ Step 5: 高频监测（defaultOpen: false）──────────────┐ │
│ │  ┌──────────────┐  ┌──────────────────────┐        │ │
│ │  │ MJO 诊断卡   │  │ RMM 相位图           │        │ │
│ │  └──────────────┘  └──────────────────────┘        │ │
│ │  ┌──────────────────────────────────────────────┐   │ │
│ │  │ 200hPa 速度势图  │ OLR 射出长波辐射图        │   │ │
│ │  └──────────────────────────────────────────────┘   │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─ Step 6: 历史参照（defaultOpen: false）──────────────┐ │
│ │  ┌────────────┐ ┌────────────┐ ┌────────────┐      │ │
│ │  │ 相似年 #1  │ │ 相似年 #2  │ │ 相似年 #3  │      │ │
│ │  │ 2015-2016  │ │ 1997-1998  │ │ 2009-2010  │      │ │
│ │  │ 强El Niño  │ │ 超强El Niño│ │ 中等El Niño│      │ │
│ │  └────────────┘ └────────────┘ └────────────┘      │ │
│ └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### 6.3 ChainType 新增类型

```typescript
// chain-sections.ts 新增 ChainType
| 'tropical'       // 热带主驱动（ENSO+IOD+验证指标）
| 'decadal'        // 年代际背景（PDO/AMO+全球温度+大西洋SST）
| 'teleconnection' // 遥相关传导（AO/NAO/EAWR/PNA）
```

### 6.4 新 CLIMATE_CHAIN_SECTIONS 配置结构

```typescript
export const CLIMATE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'overview',
    chain: 'overview',
    title: 'Step 1 · 信号总览 — 当前气候系统状态',
    defaultOpen: true,
    component: OverviewSection // 增强版：4 诊断卡摘要 + 综合判断
  },
  {
    key: 'tropical',
    chain: 'tropical',
    title: 'Step 2 · 热带主驱动 — ENSO + IOD 联合诊断',
    defaultOpen: true,
    component: TropicalSection // 新增：ENSO+IOD+TNI 合并
  },
  {
    key: 'decadal',
    chain: 'decadal',
    title: 'Step 3 · 年代际背景 — PDO/AMO + 全球变暖 + 大西洋',
    defaultOpen: true,
    component: DecadalSection // 重构自 AmplifierSection
  },
  {
    key: 'teleconnection',
    chain: 'teleconnection',
    title: 'Step 4 · 遥相关传导 — AO/NAO/EAWR/北半球遥相关',
    defaultOpen: true,
    component: TeleconnectionSection // 新增：从 RegionalSection 提取
  },
  {
    key: 'monitor',
    chain: 'monitor',
    title: 'Step 5 · 高频监测 — MJO + OLR + 对流',
    defaultOpen: false,
    component: MonitorSection // 保留：内容不变
  },
  {
    key: 'analog',
    chain: 'analog',
    title: 'Step 6 · 历史参照 — 相似气候年对比',
    defaultOpen: false,
    component: AnalogSection // 不变
  }
])
```

---

## 7. 数据依赖与组件改动范围

### 7.1 新增组件

| 组件 | 依赖的数据表/字段 | 说明 |
| --- | --- | --- |
| `TropicalSection.vue` | `oni`, `soi`, `mei`, `nino_sst`, `dmi`, `tni` | 复用 EnsoSection 和 IodSection 的现有数据聚合逻辑；新增 TNI 数据接入 |
| `TeleconnectionSection.vue` | `ao`, `nao`, `eawr`, `pna`（或 `north_teleconnection`） | 从 RegionalSection 迁移图表，数据聚合逻辑不变 |

### 7.2 重构组件

| 组件 | 变更内容 |
| --- | --- |
| `AmplifierSection.vue` → `DecadalSection.vue` | 新增：全球温度趋势图（2 张）、大西洋 SST 异常图（2 张）；调整布局为"太平洋年代际"+"大西洋年代际"双栏 |
| `OverviewSection.vue` | 新增 MJO 诊断卡摘要 + 一句话综合判断区域 |

### 7.3 删除组件

| 组件                    | 原因                                                            |
| ----------------------- | --------------------------------------------------------------- |
| `BackgroundSection.vue` | 内容移入 DecadalSection                                         |
| `IodSection.vue`        | 合并到 TropicalSection                                          |
| `RegionalSection.vue`   | 拆分到 TeleconnectionSection + DecadalSection + TropicalSection |

### 7.4 不需改动的组件

| 组件                    | 原因                                          |
| ----------------------- | --------------------------------------------- |
| `AnalogSection.vue`     | 完全不变                                      |
| `EnsoPhaseCard.vue`     | 被 TropicalSection 复用                       |
| `IodPhaseCard.vue`      | 被 TropicalSection 复用                       |
| `MjoPhaseCard.vue`      | 被 MonitorSection 继续使用                    |
| `MjoPhaseDiagram.vue`   | 被 MonitorSection 继续使用                    |
| `PdoAmoLabel.vue`       | 被 DecadalSection 复用                        |
| `BaseDashboard.vue`     | 配置驱动，无需改动                            |
| `ClimateDashboard.vue`  | 可能需要微调 impact 插槽（Overview 内容变化） |
| `climate-aggregator.ts` | 现有诊断函数保持不变                          |

---

## 8. 实现顺序建议

```
Phase 1（P0，核心架构）
  ├─ Step 1: 创建 TropicalSection.vue（ENSO+IOD+TNI 合并）
  ├─ Step 2: 创建 TeleconnectionSection.vue（从 Regional 提取遥相关型）
  ├─ Step 3: AmplifierSection → DecadalSection 重构（+全球温度+大西洋SST）
  ├─ Step 4: OverviewSection 增强（4 诊断卡摘要 + 综合判断）
  ├─ Step 5: 更新 chain-sections.ts 配置
  ├─ Step 6: 删除 BackgroundSection / IodSection / RegionalSection
  └─ Step 7: 图表迁移完整性验证（27 张逐张核对）

Phase 2（P1，数据完整性与体验）
  ├─ 图表迁移完整性自动化验证脚本
  ├─ Overview 综合判断文案优化（覆盖主要气候模态组合）
  └─ 布局微调与视觉一致性

Phase 3（P2，锦上添花）
  ├─ 分析流程面包屑导航
  ├─ 交叉验证一致性告警
  └─ 周度异常监测卡片（需确认数据源）
```

---

## 9. Open Questions（待确认）

| # | 问题 | 影响范围 | 建议 |
| --- | --- | --- | --- |
| Q1 | **图表总数确认为 27 张**：PRD 中已识别 21 张明确图表（含 4 诊断卡）。剩余 6 张需要在实际代码中核对——可能在 Niño SST 有更多分区图、MJO 有更多视角图，或 Overview 中有额外的合成图。 | 图表迁移清单完整性 | 建议在 Step 7（图表迁移验证）中，对照各 Section 组件的 ECharts 实例逐张登记 |
| Q2 | **分析流程的 6 步逻辑是否合理**：当前流程"宏观背景→主驱动→调制→传导→脉冲→历史"，是否与分析师实际工作流程一致？有无跳步或顺序调整需求？ | 整个 Section 排序 | 建议由领域分析师 review 后确认或调整 |
| Q3 | **Overview 的综合判断应该多详细**：是 1 句话还是 2-3 句的段落？是否需要包含不确定性表述（如"SOI 尚未响应，ENSO 信号待确认"）？ | OverviewSection 文案生成逻辑 | 建议先做 2-3 句版本，包含主要模态状态 + 关键不确定性 |
| Q4 | **大西洋 SST 异常和热带大西洋异常归入 Decadal 是否合理**：大西洋信号有时体现为年代际（AMO），有时体现为年际（热带北大西洋模态）。放在 Decadal 是否合适？还是应在 Teleconnection 中增加"大西洋桥接"子区域？ | DecadalSection vs TeleconnectionSection 的边界 | 建议先按 v2.0 方案归入 Decadal，如分析师反馈大西洋年际信号需要单独关注，P2 迭代调整 |
| Q5 | **MJO 相位图是否需要与其他 Section 联动**：例如当 MJO 相位 5-6（海洋性大陆抑制对流）叠加 El Niño 时，是否需要跨 Section 提示？ | MonitorSection + TropicalSection 联动 | 建议 P2 迭代，先保证独立渲染正确 |
| Q6 | **TNI 与 Niño 各区 SST 图的差异**：TNI（Trans-Niño Index）是 Niño 1+2 与 Niño 4 的标准化差，反映 ENSO 空间结构（东太平洋 vs 中太平洋型）。它与 Niño 各区 SST 时序图是否有信息重叠？是否需要二选一？ | TropicalSection 图表数量 | 建议保留两者——Niño 各区 SST 展示绝对海温异常，TNI 展示空间梯度，互为补充 |

---

## 10. 风险与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
| --- | --- | --- | --- |
| 图表迁移遗漏 | 中 | 高 | Phase 1 Step 7 逐张核对；写自动化对比脚本检查 ECharts 实例数 |
| 分析流程逻辑不被分析师接受 | 中 | 高 | Q2 由领域分析师 review；提供 6 步法的逻辑解释文档 |
| 删除旧组件时遗漏引用 | 低 | 中 | 删除前全局搜索组件名，确认无其他引用 |
| DecadalSection 内容过多（1 卡 + 8 图） | 低 | 中 | 可通过分组折叠（太平洋年代际 / 大西洋年代际 / 全球温度）优化信息密度 |
| TropicalSection 内容过多（2 卡 + 8 图） | 低 | 中 | 交叉验证组可用 Tab 切换（ONI/SOI/MEI），减少同时渲染的图表数 |

---

## 附录 A：术语表

| 缩写  | 全称                              | 中文                |
| ----- | --------------------------------- | ------------------- |
| ENSO  | El Niño-Southern Oscillation      | 厄尔尼诺-南方涛动   |
| IOD   | Indian Ocean Dipole               | 印度洋偶极子        |
| PDO   | Pacific Decadal Oscillation       | 太平洋年代际振荡    |
| AMO   | Atlantic Multidecadal Oscillation | 大西洋多年代际振荡  |
| AO    | Arctic Oscillation                | 北极涛动            |
| AAO   | Antarctic Oscillation             | 南极涛动            |
| NAO   | North Atlantic Oscillation        | 北大西洋涛动        |
| EA/WR | East Atlantic/Western Russia      | 东大西洋/西俄罗斯型 |
| PNA   | Pacific/North American Pattern    | 太平洋/北美型       |
| MJO   | Madden-Julian Oscillation         | 马登-朱利安振荡     |
| OLR   | Outgoing Longwave Radiation       | 向外长波辐射        |
| ONI   | Oceanic Niño Index                | 海洋尼诺指数        |
| SOI   | Southern Oscillation Index        | 南方涛动指数        |
| MEI   | Multivariate ENSO Index           | 多变量 ENSO 指数    |
| DMI   | Dipole Mode Index                 | 偶极子模态指数      |
| TNI   | Trans-Niño Index                  | 跨尼诺指数          |
| RMM   | Real-time Multivariate MJO        | 实时多变量 MJO 指数 |
| SST   | Sea Surface Temperature           | 海表温度            |
