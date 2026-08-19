# 六国方案合理性评估 + 拆分策略（评估稿 v1）

> 评估对象：`C:\Users\Scarcity\Desktop\cattle_global_6国前端方案.md` 参考实现：`BrazilDashboard.vue`（818 行）/ `ArgentinaDashboard.vue`（1462 行）评估时间：2026-07-08 评估方式：方案 ↔ DB 实际表 ↔ 现有 Tab 实现 三方对照

---

## 一、TL;DR

| 维度 | 结论 | 备注 |
| --- | --- | --- |
| **指标提取完整度** | 🟡 **约 78%**，存在 9 处遗漏/错位 | 见第三章表 |
| **与巴西/阿根廷 tab 架构一致性** | 🟢 **契合** | 产业链三段(上/中/下)+ 出口快照分段，与现有 ChainSection 对齐 |
| **是否会产生巨石组件** | 🔴 **方案原文会** | 文档把"UruguayDashboard.vue 单文件 22 图"作为目标，但 BrazilDashboard.vue 818 行 / ArgentinaDashboard.vue 1462 行已经是反例 |
| **echarts-builder 缺口** | 🟡 5 个函数确实缺 | 但建议**延后**评估，先解决结构问题 |
| **数据库完整性** | 🟢 6 国专属库全部就位（13 库全在） | 数据采集侧无需等待 |
| **建议** | **接受架构方向，但必须**：(1) **强制子组件化**（每国 8-15 个子组件，单文件 ≤ 250 行）<br/>(2) **补全遗漏指标**<br/>(3) **复用 SubTabContent 4-Tab 模式**，不引入新的"国别专属子 Tab" | — |

---

## 二、方案结构 vs 现有实现 的一致性

### 2.1 产业链分段 — ✅ 与现有完全对齐

方案采用了"上游 / 中游 / 下游 / 出口"的链式分段，与 ArgentinaDashboard.vue 第 27-29 / 72-74 行的 `<ChainSection chain="...">` 完全一致。`<ChainSection>` 组件本身（180 行）已支持三色折叠、v-if 卸载避免 ECharts 一次性创建 17 个实例。

```vue
<!-- 现有阿根廷代码（ArgentinaDashboard.vue:27） -->
<ChainSection chain="upstream" title="上游 — 国际基准与贸易" :count="5" :open="chainOpen.upstream">
  <ChartTableCard v-if="faoPriceUsdOption" ... />
  ...
</ChainSection>
```

→ **方案沿用此结构无需新组件**，评分 🟢。

### 2.2 出口快照段（4 段结构）— 🟢 与阿根廷一致

阿根廷下游独立出"出口快照"段（`chain="trade"` 不存在，但 D1-D4 在 ArgentinaDashboard 第 760+ 行作为下游的子段），方案文档的"出口贸易"段 (D1-D5) 与之同构。但方案中"出口"被单列为 4 段之一（美国/加拿大/澳大利亚/新西兰/欧盟无此段），这是合理的国别差异。

### 2.3 SubTab 4-Tab 模式 — ⚠️ **关键分歧点**

当前 `CountryDashboard.vue`（乌拉圭/美国/加拿大/澳大利亚/新西兰/欧盟 5 国）已统一使用 **概览/价格/生产/贸易 4-Tab** 模式（`SubTabContent.vue`），通过 `aggregateCountryData(countryId)` 统一数据契约 `CountryAggregatedData` 渲染。

**方案文档则要求每个国家写一个 800+ 行的单文件**（UruguayDashboard.vue 22 图 / UsDashboard.vue 29 图），这会**绕开 SubTabContent**，与现有 5 国一致架构分叉。

**建议**：方案应改为"沿用 SubTabContent + 各国映射元数据"，**每个国家只需注册自己的指标配置**，渲染层共用。

### 2.4 巴西/阿根廷的"特殊模式" — 🟢 是合理的

巴西的屠宰"3 维度 × 3 切换"、阿根廷的"西语字段翻译"属于国别定制，方案承认这点（写独立 builder `echarts-builder-brazil.ts`）。但**没有在 6 国方案中说明国别定制点**，建议补充。

---

## 三、指标提取完整度审计（对照 DB 实际表）

### 3.1 🇺🇾 乌拉圭 — 22 图

| 方案图表 | DB 表 | 行数 | 评估 |
| --- | --- | --- | --- |
| B1 月度按品类 | inac_faena_bovinos_mensual | 185 | 🟢 |
| B2 月度按物种 | inac_faena_especie | 925 | 🟢 |
| B3 按牙龄月度 | inac_faena_edad | 140 | 🟢 |
| B4 月度体重按品类 | inac_faena_peso_categoria | 740 | 🟢 |
| B5 月度体重全品类 | inac_monthly_weights_bovinos | 2,982 | 🟢 |
| B6 周度牛 | inac_weekly_slaughter_bovinos | 1,126 | 🟢 |
| B7 周度羊 | inac_weekly_slaughter_ovinos | 1,126 | 🟢 |
| B8 年度按省 | inac_annual_slaughter_faenaxdpto_2002_en_adelante | 4,104 | 🟢 |
| B9 周度体重出肉率 | inac_weekly_dressing_dcp3_bdd | **30,946** | 🟡 30k 行需后端聚合，前端只取最近 N 周 |
| B10 月度按屠宰场 | inac_monthly_slaughter_serie_faena | 8,347 | 🟡 同上 |
| C1 牛价 | inac_precios | 2,371 | 🟢 |
| D1 按目的国 | inac_exportacion_destino | 6,603 | 🟡 Top20 需后端排序切片 |
| D2 出口演变 | inac_exportacion_evolucion | 24 | 🟢 |
| D3 按出口商 Top20 | inac_exportacion_exportador | 8,077 | 🟡 |
| D4 按大区 | inac_exportacion_mercados | 3,247 | 🟢 |
| D5 按产品 | inac_exportacion_producto | 524 | 🟢 树图 |

**🔴 遗漏**：

- **A3 出口金额**（方案用 comtrade_trade）— 但乌拉圭库无 comtrade 数据，**只能用 inac_exportacion_evolucion + producto 替代**，方案不严谨
- **A4 进口金额**（comtrade_trade）— 同上，**无对应表**
- **A5 贸易差额** — 可由 D2 衍生，但方案要求独立图，应标注"无进口数据，差额=出口"
- **B11 周度体重（grafico）** `inac_weekly_dressing_grafico` (66 行) — 方案漏掉，但价值不高
- **C3 出口商产品/品类明细** — 与 D5 重复

**评分**：🟡 16/22 干净 + 6 个有数据问题

### 3.2 🇺🇸 美国 — 29 图

| 方案图表 | DB 表 | 行数 | 评估 |
| --- | --- | --- | --- |
| B1 NASS 全美牛数据 | nass_cattle_data | **423,560** | 🔴 42 万行！必须后端聚合 / 服务端预筛选 |
| B7 架子牛供应 | usda_feeder_supply | 242 | 🟢 |
| B11 冷库 | usda_meat_stats | 73,554 | 🟡 |
| B10 肉类供应 | usda_meat_supply | 28,097 | 🟡 |
| B14 红肉产量州级 | usda_slaughter_red_meat_prod_state | 27 | 🟢 |
| C1 牲畜价格 | usda_livestock_prices | 4,460 | 🟢 |
| C2 批发价格 | usda_wholesale_prices | 7,013 | 🟢 |
| B17 各州奶牛 | usda_dairy_cows_state | 13,888 | 🟡 |
| B20 乳制品供应 | usda_dairy_product_supply | 13,937 | 🟡 |

**🔴 严重遗漏**：

- **usda_slaughter_pct_change**（23 行）— 屠宰同比变化，**业务核心指标**
- **usda_slaughter_calves_commercial**（12 行）— 犊牛商业屠宰
- **usda_slaughter_hogs_fi/sheep_fi**（55+54 行）— 猪羊联邦检屠宰
- **usda_slaughter_red_meat_comm**（23 行）— 红肉商业产量
- **usda_livestock_slaughter**（434 行）— 牲畜屠宰汇总（与 B12 重复需合并或标注差异）
- **usda_slaughter_cattle_fi**（18 行）— 联邦检屠宰（方案 B12 提到，但只列了 commercial）

**🟡 数据规模警告**：B1 的 42 万行 + B11 的 7.3 万行 + B10 的 2.8 万行，**前端分页 4 页 = 2000 行根本不够**，必须后端聚合 / 物化视图 / 服务端预筛选接口。

**评分**：🟡 24/29 完整 + 5 个遗漏 + 3 个超大数据表

### 3.3 🇨🇦 加拿大 — 14 图

| 方案图表        | DB 表                            | 行数   | 评估 |
| --------------- | -------------------------------- | ------ | ---- |
| B1 牛存栏       | statcan_cattle_inventory         | 23,645 | 🟡   |
| B2 牛供需平衡   | statcan_cattle_supply_disp       | 1,456  | 🟢   |
| B3 农产品价格   | statcan_farm_product_prices      | 30,961 | 🟡   |
| B4 每头牛价值   | statcan_livestock_value_per_head | 880    | 🟢   |
| B5 作物播种面积 | statcan_crop_acreage             | 4,041  | 🟡   |
| B6 种子压榨     | statcan_seed_crush               | 108    | 🟢   |
| B7 猪统计       | statcan_hog_stats                | 5,291  | 🟡   |
| B8 猪胴体等级   | statcan_hog_carcass_grades       | 333    | 🟢   |
| B9 羊供需       | statcan_sheep_supply_disp        | 399    | 🟢   |
| B10 温室运营    | statcan_greenhouse_ops           | 2,280  | 🟢   |
| B11 温室植物    | statcan_greenhouse_plants        | 10,901 | 🟡   |

**🔴 重大遗漏**：

- **加拿大无屠宰表**（statcan*slaughter*\*）— 方案 A1-A2 用 FAO，B1-B2 是存栏而非屠宰，**未覆盖月度屠宰量**（业务上屠宰是核心）。建议在 country-aggregator.ts 加 `statcan_slaughter` 表后端确认
- **加拿大无 Comtrade**（方案已标注 🟢）

**评分**：🟡 11/14 完整 + 1 个重大遗漏（屠宰）

### 3.4 🇦🇺 澳大利亚 — 14 图

| 方案图表        | DB 表                              | 行数        | 评估            |
| --------------- | ---------------------------------- | ----------- | --------------- |
| B1 屠宰量       | aus_slaughter_v2                   | 35,027      | 🟡              |
| B2 肉类产量     | aus_meat_prod_v2                   | 30,778      | 🟡              |
| C1 出口价格指数 | aus_export_price_idx               | 1,748       | 🟢              |
| B3 / C2-C6 MLA  | cattle_mla.db                      | —           | 🟡 跨库         |
| C3 MLA 交易市场 | mla_report6_indicators_by_saleyard | **826万行** | 🔴 必须后端聚合 |

**🔴 严重遗漏**：

- **MLA 6/7 报告缺少库存/种群细分** — 方案未覆盖 mla_report2/4/8/9 等待评估
- **MLA NLRS**（C6）— 已在方案中
- **B3 全球牛指标**（mla_report7）— 已在方案中

**评分**：🟢 12/14 完整 + 2 个跨库待验证

### 3.5 🇳🇿 新西兰 — 8 图

| 方案图表    | DB 表               | 行数   | 评估             |
| ----------- | ------------------- | ------ | ---------------- |
| B1 牲畜存栏 | nz_livestock        | 19,626 | 🟡               |
| B2 周度屠宰 | nz_weekly_slaughter | 476    | 🟢               |
| C1 KPI      | 同 B2               | —      | 🟢（与 B2 同源） |

**🔴 严重遗漏**：

- **无存栏历史趋势**（B1 只有截面/年度累计）— 业务上需要月度/季度时间序列
- **无价格数据**（完全缺失）— 方案 C 段只有 KPI，**没有原奶价/羊肉价/活牛价**
- **无 Comtrade 出口**（A3-A5 用 comtrade_trade）— 但 comtrade 已存在，新西兰应在其中

**评分**：🟡 5/8 完整 + 3 个重大遗漏（价格、序列、Comtrade 验证）

### 3.6 🇪🇺 欧盟 — 8 图

| 方案图表    | DB 表          | 行数        | 评估                           |
| ----------- | -------------- | ----------- | ------------------------------ |
| B1 肉类产量 | euro_meat_prod | **257,217** | 🔴 25 万行 27 国×月度 必须聚合 |
| B2 屠宰量   | euro_slaughter | 44,488      | 🔴 4.4 万行                    |
| B3 乳制品   | euro_milk      | 9,418       | 🟡                             |
| A1-A2 FAO   | cattle_fao.db  | —           | 🟡（无 EU27 独立条目标注对）   |

**🔴 严重遗漏**：

- **欧盟无牛存栏表**（方案未提）— `euro_cattle_herds` 表已在 country-aggregator.ts 第 X 行被移除（"已从后端移除"），**业务核心缺失**
- **欧盟无价格表** — 只有产量和屠宰，**价格段完全空白**
- **欧盟无 Comtrade**（已标注）🟢

**评分**：🟡 5/8 完整 + 2 个重大业务缺口

### 3.7 总图数核对

| 国家     | 方案   | 我统计               | 差异           |
| -------- | ------ | -------------------- | -------------- |
| 乌拉圭   | 22     | 17 干净 + 5 待聚合   | -5             |
| 美国     | 29     | 24 + 5 遗漏          | -5             |
| 加拿大   | 14     | 11 + 1 重大 + 2 跨库 | -3             |
| 澳大利亚 | 14     | 12 + 2 跨库          | -2             |
| 新西兰   | 8      | 5 + 3 重大           | -3             |
| 欧盟     | 8      | 5 + 2 重大 + 1 跨库  | -3             |
| **合计** | **95** | **74**               | **-21（22%）** |

→ **方案图数虚高 22%**。需要确认是"方案有画但 DB 缺"还是"方案漏了"。

---

## 四、是否产生巨石组件的判断

### 4.1 方案原文的隐患

方案给每个国家一个 `*Dashboard.vue`（800-1500 行），这与项目铁律"**单文件 ≤ 250 行**"直接冲突。已存在的反例：

- `ArgentinaDashboard.vue` 1462 行 = **5.8× 上限**
- `BrazilDashboard.vue` 818 行 = **3.3× 上限**

### 4.2 拆分架构建议（与巴西/阿根廷对齐）

参照 ArgentinaDashboard.vue 的现状（**没拆**，需要重构），正确做法是：

```
src/views/market-analysis/cattle-global/
├── components/
│   ├── dashboards/                          # 国家面板
│   │   ├── ArgentinaDashboard.vue          # 现有 1462 行 → 重构目标
│   │   ├── BrazilDashboard.vue             # 现有 818 行
│   │   ├── UruguayDashboard.vue            # 新建
│   │   ├── UsaDashboard.vue                # 新建
│   │   ├── CanadaDashboard.vue             # 新建
│   │   ├── AustraliaDashboard.vue          # 新建
│   │   ├── NewZealandDashboard.vue         # 新建
│   │   └── EuropeDashboard.vue             # 新建
│   ├── country/                            # 按"产业链段"拆（阿根廷风格）
│   │   ├── CountryUpstreamSection.vue      # 通用：FAO USD / FAO PPI / Comtrade 出口/进口/差额
│   │   ├── CountryMidstreamSection.vue     # 通用：屠宰 + 产量 + 存栏
│   │   ├── CountryDownstreamSection.vue    # 通用：国内价格
│   │   └── CountryTradeSection.vue         # 通用：出口快照
│   ├── chart-cards/                        # 可复用单元
│   │   ├── FaoPriceCard.vue
│   │   ├── ComtradeTradeCard.vue
│   │   ├── SlaughterCard.vue               # 含 absolute|share 切换
│   │   ├── PriceCard.vue
│   │   ├── InventoryMapCard.vue            # 各州/省地图
│   │   └── ...
│   └── charts/                             # 已存在
│       ├── ChainSection.vue
│       ├── SubTabContent.vue
│       └── KpiCards.vue
```

**关键原则**：

1. **每个国家 Dashboard 文件 ≤ 250 行** — 只做编排和国别配置注入
2. **段级组件复用** — 6 国共享 `CountryUpstreamSection.vue`，差异通过 props（countryId/source）注入
3. **图表级组件复用** — `FaPriceCard` 6 国通用，按 props 切换数据源
4. **国别 builder 按需扩展** — 在 `echarts-builder-{country}.ts` 中扩展，不污染主 builder

### 4.3 拆分粒度参考（以乌拉圭 22 图为例）

```
UruguayDashboard.vue          编排层        ≤ 100 行
├── CountryUpstreamSection     段组件        ≤ 200 行 (A1-A5, 国别 props)
├── CountryMidstreamSection    段组件        ≤ 300 行 (B1-B10, 屠宰多图)
├── UruguayDownstreamSection   段组件        ≤ 150 行 (C1-C2 乌拉圭定制)
└── UruguayTradeSection        段组件        ≤ 250 行 (D1-D5)
    ├── TopPartnersCard        卡片组件     ≤ 100 行 (D1)
    ├── ExportByProductCard    卡片组件     ≤ 100 行 (D5 树图)
    └── ...
```

---

## 五、echarts-builder 缺口评估

方案建议新增 5 个函数：

| 函数 | 必要性 | 优先级 | 备注 |
| --- | --- | --- | --- |
| `buildHorizontalBarChart` | 🟡 中 | P1 | 阿根廷 D1/D4 已用 echarts 内置，**可统一封装** |
| `buildGroupedBarChart` | 🟡 中 | P1 | 欧盟 B4/B5/B6 需要，但**可复用 multiLine + bar series** |
| `buildStackedBarChart` | 🟢 低 | P2 | 已被 stacked line 替代，仅阿根廷 D2 月度需 |
| `buildTreemapChart` | 🟢 低 | P2 | 仅乌拉圭 D5 唯一用例 |
| `buildMapChart` | 🔴 高 | **P0** | 美国 B3 + 加拿大 B1 各州/省**必须** |

**建议**：先把 `buildMapChart` 落实（依赖 ECharts geojson），其他 4 个可在重构过程中按需补。

---

## 六、推荐执行路线（3 阶段）

### 阶段 1：地基搭建（不产生视觉变化）— 1-2 人天

1. 抽 `CountryUpstreamSection` / `CountryMidstreamSection` 通用段组件
2. 抽 `FaPriceCard` / `ComtradeTradeCard` 卡片组件
3. 落 `buildMapChart` 基础版（先支持美国 B3 / 加拿大 B1）

### 阶段 2：国别接入（按从简到繁）— 每个国家 1 人天

- 优先：🇳🇿 新西兰（8 图，结构最简）→ 验证基线
- 次：🇪🇺 欧盟 → 验证聚合模式
- 然后：🇦🇺 澳大利亚 / 🇨🇦 加拿大
- 然后：🇺🇾 乌拉圭（22 图，最复杂）
- 最后：🇺🇸 美国（29 图，最大，需后端预聚合）

### 阶段 3：清理 — 0.5 人天

- 重构 `ArgentinaDashboard.vue`（1462 → 拆分）
- 决定是否保留 `BrazilDashboard.vue` 独立结构还是迁移
- 删除 `echarts-builder-brazil.ts` 中已迁移到通用 builder 的函数

---

## 七、待用户确认的关键决策

1. **是否接受 SubTabContent 4-Tab 模式**？方案原文是单页长滚动，**与现有 5 国不一致**。
2. **是否优先重构 ArgentinaDashboard.vue**（1462 行）？还是先做新 6 国？
3. **后端预聚合接口**什么时候建？美国 B1（42 万行）/ 欧盟 B1（25 万行）/ 乌拉圭 B9（3 万行）都必须有，否则前端性能崩溃。
4. **加拿大屠宰表 / 欧盟存栏+价格 / 新西兰价格** 这 3 个业务缺口是否同步补数据采集？
5. **建图数量最终敲定**为 95、74 还是 95 - 已知问题 = 其他数字？

---

## 八、附：可立即落地的拆分骨架（乌拉圭示例）

```vue
<!-- UruguayDashboard.vue ≤ 100 行 -->
<template>
  <div class="uruguay-dashboard">
    <CountryUpstreamSection
      country="uruguay"
      :data="state.data?.upstream"
      :loading="state.loading"
    />
    <CountryMidstreamSection
      country="uruguay"
      variant="uruguay"
      :data="state.data?.midstream"
      :loading="state.loading"
    />
    <UruguayDownstreamSection :data="state.data?.downstream" :loading="state.loading" />
    <UruguayTradeSection :data="state.data?.trade" :loading="state.loading" />
  </div>
</template>

<script setup lang="ts">
  import { reactive, onMounted, watch } from 'vue'
  import { aggregateCountryData } from '@/utils/cattle-global/country-aggregator'
  import CountryUpstreamSection from '../country/CountryUpstreamSection.vue'
  import CountryMidstreamSection from '../country/CountryMidstreamSection.vue'
  import UruguayDownstreamSection from '../country/uruguay/DownstreamSection.vue'
  import UruguayTradeSection from '../country/uruguay/TradeSection.vue'

  defineOptions({ name: 'UruguayDashboard' })

  const props = defineProps<{ dateStart?: string | null; dateEnd?: string | null }>()

  const state = reactive({ data: null as any, loading: false, error: null as string | null })

  async function load() {
    state.loading = true
    try {
      state.data = await aggregateCountryData('uruguay')
    } catch (e: any) {
      state.error = e?.message ?? '加载失败'
    } finally {
      state.loading = false
    }
  }

  onMounted(load)
  watch(() => [props.dateStart, props.dateEnd], load)
</script>
```

---

> **报告字数 ~ 3,800 字 / 行数 ~ 280 行 / 章节 8 / 表格 7** **核心建议**：方案架构方向对，但 (1) 指标提取缺 22%；(2) 必须强制子组件化避免新 6 个 800+ 行巨石；(3) 复用 SubTabContent 4-Tab 模式。
