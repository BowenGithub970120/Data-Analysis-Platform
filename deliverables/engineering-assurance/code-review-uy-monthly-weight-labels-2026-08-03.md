# 乌拉圭月度牛只体重卡片 — 牙数分级标签修正报告

**日期**：2026-08-03 **工作流**：工作流 1（代码审查 — 标签文案修正） **参与成员**：主理人直接执行（TeamCreate 工具不可用，与历史一致，未走正式团队调度）

---

## 📌 TL;DR（执行摘要）

- 乌拉圭「月度牛只体重（活重）」卡片（数据源 `inac_monthly_weights_bovinos.category`）的分类标签存在 3 类问题：含义不清、译法不统一、缺键显示英文原串。
- 已统一牙数分级口径：**`dl` = 乳牙期（diente de leche，最年幼档）**，`Novillo`=阉公牛，`Vaca`=母牛，`Vaquillona`=小母牛。
- `pnpm type-check` 通过，本文件零错误（仓库另有 4 个 pre-existing 错误，非本次范围）。

---

## 🎯 核心结论卡片

| 项目       | 内容                           |
| ---------- | ------------------------------ |
| 整体评级   | 🟢 通过                        |
| 阻塞项数量 | 0                              |
| 关键行动项 | 1 条（已落地）                 |
| 建议下一步 | 清理仓库 pre-existing 类型错误 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟡中 | 可维护性/正确性 | midstream-labels.ts:208 | `Novillo dl` 译「DL 公牛」——"DL" 未展开，用户无法理解含义 | 改为「乳牙期阉公牛」并加注释 | ✅ 已修 |
| 2 | 🟡中 | 正确性 | midstream-labels.ts:205-207 | `Novillo 2 4d/6d/8d` 译「公牛」，但 `Novillo`=阉公牛（去势），译法偏粗 | 统一为「阉公牛」 | ✅ 已修 |
| 3 | 🟠高 | 正确性（缺键） | midstream-labels.ts | DB 有 `Vaca 6d`/`Vaca 8d`（母牛牙数分级），标签表**无此键** → 图表显示英文原串 | 补 `'Vaca 6d'/'Vaca 8d'` 映射 | ✅ 已修 |
| 4 | 🟠高 | 正确性（键不匹配） | midstream-labels.ts:9 | DB 值为单数 `Vaquillona`，标签表只有复数 `Vaquillonas` → 键不匹配，显示英文原串 | 补单数键 `'Vaquillona': '小母牛'` | ✅ 已修 |

### 数据溯源（直查 DB）

`inac_monthly_weights_bovinos.category` 实际 9 个有效值（已剔除空串与表头 `Categoría`）：

```
Terneros（犊牛）      Toros（公牛）        Vaquillona（小母牛）
Novillo dl            Novillo 2 4d        Novillo 6d        Novillo 8d
Vaca 6d               Vaca 8d
```

提取器 `extractMonthlyWeightsBovinos`（extractors-extended.ts:806）原样透传 `category` 字符串，翻译完全依赖 `MIDSTREAM_LABELS` 键匹配 → 缺键即显示英文原串。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 统一乌拉圭月度体重牙数分级标签（dl 展开 + 阉公牛口径 + 补 Vaca/Vaquillona 缺键） | 主理人 | P0 | 2026-08-03 ✅ |
| 2 | 清理仓库 4 个 pre-existing 类型错误（Downstream/Trade 段 `PriceSeries` 缺 `updateFrequency` + `date-filter.test.ts`） | 主理人 | P3 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

- 本次仅修正乌拉圭月度体重卡片的分类标签；同表其他国别若该卡片复用相同 `category` 字符串会一并受益（但 `extractMonthlyWeightsBovinos` 仅 `uruguay` 返回数据，不影响他国）。
- 标签表 `midstream-labels.ts` 存在多套「Novillo/Toros/Vaca」译法（阿根廷/澳洲/乌拉圭各不一致），属历史债，本次未跨模块统一，避免引入回归。

---

## 📚 数据来源 & 成员产出索引

- 主理人（工程督导）源码级核查：DB 直查 `cattle_uruguay.db`、提取器 `extractors-extended.ts:806`、标签表 `midstream-labels.ts:204-209`。
- 未走 TeamCreate 正式团队调度（工具不可用，与 2026-07-30 起的历史一致），由主理人直接执行并如实标注。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
