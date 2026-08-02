# 气候Tab硬编码修复报告

**日期**：2026-08-02
**工作流**：硬编码审计修复（扩展工作流1：代码审查 + 修复实施）
**参与成员**：Archi（架构师）、Cody（代码审查师）

---

## 📌 TL;DR

- 基于上一轮硬编码审计（`hardcode-audit-climate-tab-2026-08-02.md`）的 7 个需修复项，全部完成
- 后端 4 项：NDVI end_year 钳制、FREQUENCY_MAP 补 pastureDrought + 占位符兜底、_TABLES 动态合并、GRACE CSV 过期检测
- 前端 3 项：SOI 阈值注释、IOD 回退警告、ANALOG_EVENT_META 维护说明
- 所有修改已验证落地，无破坏性变更

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过 |
| 阻塞项数量 | 0 |
| 修改文件数 | 5（后端 4 + 前端 1） |
| 破坏性变更 | 无 |

---

## 🔧 后端修复（Archi）

### 修复 1: NDVI end_year 钳制（HC-S01）✅
**文件**：`pasture_ndvi_adapter.py:137-139`

删除了 `if current_year - start_year <= 1: end_year = start_year` 钳制逻辑，现在始终使用 `current_year` 作为 `end_year`。NASA POWER API 的 422 回退逻辑已在后续代码中处理超出范围的情况。

### 修复 2a: FREQUENCY_MAP 补 pastureDrought（HC-H03）✅
**文件**：`climate_adapter.py:312`

```python
"pasture_drought": "monthly_early",
```

### 修复 2b: 占位符极端值兜底（HC-H03）✅
**文件**：`climate_adapter.py:580`

在 `_is_placeholder()` 函数开头增加 `abs(value) > 10000` 极端值过滤，兜底 NOAA 未来可能引入的新占位符值。

### 修复 3: _TABLES 动态合并 CLIMATE_INDICES（HC-S02）✅
**文件**：`climate_collector.py:71-76`

从 `climate_adapter.py` 导入 `CLIMATE_INDICES`，在 `_fetch_external` 中动态提取表名集合与 `_TABLES` 做并集，避免两处硬编码不同步导致新增数据源表无法同步到目标 DB。

### 修复 4: GRACE CSV 过期检测（HC-H04）✅
**文件**：`grace_adapter.py:107-123, 248-274`

新增 `_extract_csv_end_date()` 和 `_months_since()` 两个辅助函数。CSV 存在时从文件名正则提取截止日期，若距今 > 6 个月则打 WARNING 日志并回退到模拟模式（SPEI 反推）。

---

## 🔧 前端修复（Cody）

### 修复 5: SOI 阈值注释（HC-S03）✅
**文件**：`climate-signals.ts:147`

```typescript
// SOI 阈值 ±7：澳大利亚 BOM 官方标准（NOAA 使用 ±8，此处取 BOM 标准以保持与 BOM ENSO 判定一致）
```

`EnsoPhaseCard.vue` 已确认使用 ±7，无需修改。

### 修复 6: IOD 7天回退警告（HC-H02）✅
**文件**：`climate-signals.ts:235-236, 258-262, 276, 320`

`IodDiagnosis` 接口新增可选字段 `dataDelayWarning?: string`。当 BOM 周度数据延迟 >7 天回退到 CPC 月度数据时，返回对象中携带警告信息。向后兼容，现有组件无需修改。

### 修复 7: ANALOG_EVENT_META 维护说明（HC-H01）✅
**文件**：`climate-signals.ts:489-498`

JSDoc 注释扩展为完整维护说明：每季度检查提醒、事件窗口约束、TODO 后端化计划。数据结构未改动。

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 验证 NDVI 增量模式跨年采集正常 | 开发者 | P1 | 下次 fetch 后检查 |
| 2 | 验证 GRACE CSV 过期后自动回退模拟模式 | 开发者 | P1 | 下次 fetch 后检查 |
| 3 | 确认 climate_collector 增量同步覆盖所有 CLIMATE_INDICES 表 | 开发者 | P1 | 下次同步后检查 |
| 4 | IodPhaseCard.vue 接入 dataDelayWarning 字段显示警告横幅 | 前端 | P2 | 后续迭代 |
| 5 | ANALOG_EVENT_META 迁移至后端数据库（TODO） | 后端 | P3 | 后续架构迭代 |

---

## ⚠️ 待完善 / 已知局限

- `dataDelayWarning` 字段已定义但前端组件尚未消费，需要后续在 `IodPhaseCard.vue` 中接入
- ANALOG_EVENT_META 仍为前端硬编码，TODO 标记了未来后端化方向
- GRACE CSV 过期检测依赖文件名格式 `YYYYMM_YYYYMM`，如果文件名格式变更需同步更新正则

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：`pasture_ndvi_adapter.py`、`climate_adapter.py`、`climate_collector.py`、`grace_adapter.py` 修改
- Cody（代码审查师）原始产出：`climate-signals.ts` 修改

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
