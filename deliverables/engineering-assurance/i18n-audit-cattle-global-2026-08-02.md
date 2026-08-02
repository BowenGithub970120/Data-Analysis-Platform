# Global Cattle 前端 i18n 审计报告 — 图表与 Tooltip 未中文化项

**日期**：2026-08-02
**工作流**：自定义 i18n 审计（逐个 Tab/图表检查）
**参与成员**：Cody（代码审查师）、Rex（SRE 工程师）、Tessa（测试专家）、Archi（系统架构师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：Global Cattle 模块的中文化程度很高（95%+ 的图表标题、tooltip、标签已中文化），翻译字典 `midstream-labels.ts` 覆盖了 500+ 条目。发现 4 类问题共约 18 处英文未翻译。
- 严重度分布：🔴严重 3 项 / 🟠高 1 项 / 🟡中 0 项 / 🟢低 0 项
- 阻塞/非阻塞：非阻塞（所有问题可独立修复，不依赖后端变更）
- 最影响用户的是：HTML 导出文件标题显示英文 "Cattle Global"、USDA 市场价格表 indicator 名称全英文、澳大利亚活牛指标选择器中的 "Feeder Steer" / "Heavy Steer"

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（需修复 3 项 🔴 后通过） |
| 阻塞项数量 | 0 |
| 关键行动项 | 4 条 |
| 建议下一步 | 按优先级修复 4 类问题，预计 30 分钟内可全部完成 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
|---|--------|------|---------|---------|---------|------|
| 1 | 🔴严重 | 用户可见文本 | `composables/use-export.ts:162,169` | HTML 导出文件 `<title>` 和 `<h1>` 中使用英文 `Cattle Global — ${title}` | 改为 `全球肉牛 — ${title}` | Cody / Tessa |
| 2 | 🔴严重 | 用户可见文本 | `components/global/USDAMarketPriceTable.vue:102-111` | USDA 市场价格表 10 个 indicator 名称全英文：`Slaughter Steers`、`Slaughter Heifers`、`Slaughter Cows`、`Choice Cutout`、`Select Cutout`、`Comprehensive Cutout`、`Chuck`、`Round`、`Loin`、`Rib` | 添加翻译映射或直接硬编码中文：屠宰阉公牛、屠宰小母牛、屠宰母牛、精选级分割肉、优选级分割肉、综合分割肉、肩肉、后腿肉、腰肉、肋排 | Tessa / Rex |
| 3 | 🔴严重 | 用户可见文本 | `components/australia/AustraliaLiveCattlePricesSection.vue:72` | 澳洲活牛指标下拉选项中 `Feeder Steer`、`Heavy Steer` 显示英文 | `Feeder Steer` → `育肥阉牛`，`Heavy Steer` → `重型阉牛`（EYCI/WYCI/NRSI 为行业通用缩写可保留） | Cody / Archi |
| 4 | 🟠高 | Tooltip | `composables/use-country-downstream-charts.ts:106` | 加拿大 PPI 指数图表 `unit: 'Index'` 在 tooltip 中显示为 "单位: Index" | 改为 `unit: '指数'` | Cody |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | `use-export.ts:162,169` — `Cattle Global` → `全球肉牛` | 开发者 | P0 | 5min |
| 2 | `USDAMarketPriceTable.vue:102-111` — 10 个 USDA indicator 英文名添加中文映射（可用对象映射 `USDA_INDICATOR_LABELS`） | 开发者 | P0 | 10min |
| 3 | `AustraliaLiveCattlePricesSection.vue:72` — `Feeder Steer`/`Heavy Steer` 添加翻译 | 开发者 | P0 | 5min |
| 4 | `use-country-downstream-charts.ts:106` — `'Index'` → `'指数'` | 开发者 | P1 | 2min |

---

## ⚠️ 待完善 / 已知局限

- 本次审计聚焦于图表标题、tooltip、标签、section 标题等用户可见文本。未覆盖数据源名称（如 API 返回的原始 source 字段），这些字段在 `midstream-labels.ts` 中已有映射但在 tooltip 的 `metaToSubtext` 中使用了原始值
- `toLocaleString('en-US')` 在 15 处用于数字千分位格式化 — 不影响中文化，仅影响千分位分隔符（逗号 vs 空格），属于格式偏好而非翻译问题
- EYCI/WYCI/NRSI/ONI/RONI/SOI/MEI/NDVI/PDSI 等气候/畜牧行业通用缩写保留英文可接受
- `midstream-labels.ts` 翻译字典已覆盖 500+ 条目（USDA NASS 属性、乌拉圭屠宰场/出口商名、澳洲省份、美国区域等），整体中文化质量高

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：巴西 Dashboard、阿根廷 Dashboard、config/tabs.ts 的检查报告
- Rex（SRE 工程师）原始产出：美国 Dashboard、期货图表、美国 sections 的检查报告
- Tessa（测试专家）原始产出：通用国家 Dashboard、专题 Dashboard、composables 的检查报告
- Archi（系统架构师）原始产出：气候/牧区/海运/澳大利亚/英国/ECharts 工具函数的检查报告

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
