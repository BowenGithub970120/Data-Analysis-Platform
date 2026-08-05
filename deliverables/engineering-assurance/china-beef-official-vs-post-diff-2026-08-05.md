# 中国牛肉供需平衡表 — USDA Official vs New Post 数据差异清单

- 日期：2026-08-05
- 报告来源：
  - **CH2026-0018**《Livestock and Products Semi-Annual》2026-02-19 发布（最新，当前有效）
  - **CH2025-0165**《Livestock and Products Annual》2025-09-05 发布（上一版，供修订链对照）
- 本地副本：`data/gain2026-CH2026-0018-semi.pdf` / `data/gain2025-CH2025-0165.pdf`
- 说明：psd_raw（2026-07-30 拉取，= 页面展示值）与 USDA API 100% 一致，采用的是 **New Post 列**；以下差异均为 **USDA Official（华盛顿总部）** 与 **New Post（FAS 北京）** 两套口径的分歧。

---

## 1. 当前有效差异（CH2026-0018，2026-02 版）

### 1.1 Cattle 表（Animal Numbers, Cattle，千头）

| 年份 |                    指标 | USDA Official | New Post（psd_raw） | 差异 |
| ---- | ----------------------: | ------------: | ------------------: | ---- |
| 2025 |  Production (Calf Crop) |        45,600 |          **45,900** | +300 |
| 2025 |           Total Imports |            40 |              **30** | -10  |
| 2026 |           Total Imports |            40 |              **30** | -10  |
| 2025 | Other / Total Slaughter |        51,000 |          **51,330** | +330 |
| 2025 |       Loss and Residual |         1,019 |             **979** | -40  |
| 2026 |       Loss and Residual |         1,049 |           **1,039** | -10  |
| 2025 |            Total Supply |       146,110 |         **146,400** | +290 |
| 2026 |            Total Supply |       138,120 |         **138,110** | -10  |
| 2025 |      Total Distribution |       146,110 |         **146,400** | +290 |
| 2026 |      Total Distribution |       138,120 |         **138,110** | -10  |

**无差异**：Total Cattle Beg. Stks、Dairy Cows、Beef Cows（2024-2026 三年两口径已完全一致）、Total Exports、Cow/Calf Slaughter、Ending Inventories。

> ⚠️ 重要：**Beef Cows Beg. Stocks 在 CH2026-0018 中已无差异**（2024=50,000、2025=49,000、2026=47,000，两口径一致）。之前"57,500 vs 50,000"的分歧只存在于 CH2025-0165（2025-09）时点，USDA 已于 2026-02 把 Official 修订为与 Post 一致。

### 1.2 Beef 表（Meat, Beef and Veal，千吨 CWE）

| 年份 |                         指标 | USDA Official | New Post（psd_raw） | 差异 |
| ---- | ---------------------------: | ------------: | ------------------: | ---- |
| 2025 |                   Production |         7,790 |           **8,010** | +220 |
| 2026 |                   Production |         7,560 |           **7,600** | +40  |
| 2025 |                      Imports |         3,815 |           **3,658** | -157 |
| 2026 |                      Imports |         3,750 |           **3,500** | -250 |
| 2025 |                      Exports |            23 |              **24** | +1   |
| 2025 | Human/Total Dom. Consumption |        11,582 |          **11,644** | +62  |
| 2026 | Human/Total Dom. Consumption |        11,290 |          **11,080** | -210 |
| 2025 |                 Total Supply |        11,605 |          **11,668** | +63  |
| 2026 |                 Total Supply |        11,310 |          **11,100** | -210 |
| 2025 |           Total Distribution |        11,605 |          **11,668** | +63  |
| 2026 |           Total Distribution |        11,310 |          **11,100** | -210 |
| 2025 |        Slaughter (Reference) |        51,000 |          **51,330** | +330 |

**无差异**：2024 全部字段、Beginning/Ending Stocks（恒 0）。

---

## 2. psd_raw 与最新报告（CH2026-0018）Post 列的差异（报告发布后的再次修订）

psd_raw 拉取时间 2026-07-30 晚于报告（2026-02-19），以下字段 USDA 在报告后又修订过：

| 年份 |             指标 | 报告 Post（02月） | psd_raw（07-30，当前） | 说明       |
| ---- | ---------------: | ----------------: | ---------------------: | ---------- |
| 2026 |     Beef Imports |             3,500 |              **3,200** | 已下调 300 |
| 2026 |     Beef Exports |                20 |                 **25** | 已上调 5   |
| 2026 | Beef Consumption |            11,080 |             **10,775** | 已下调 305 |

Cattle 维度：psd_raw 与 CH2026-0018 Post 列 **完全一致**（2026-02 后无修订）。

---

## 3. 上一版报告（CH2025-0165，2025-09）曾存在、现已消除的差异

### 3.1 Cattle 表（已在 2026-02 版消除的差异）

| 年份 | 指标 | 当时 Official | 当时 Post | 现状 |
| --- | --: | --: | --- | --- |
| 2024 | Beef Cows | 57,500 | 50,000 | ✅ 已一致（Official 下调至 50,000） |
| 2025 | Beef Cows | 56,000 | 49,000 | ✅ 已一致（49,000） |
| 2024 | Calf Crop | 52,000 | 47,500 | ✅ 已一致（47,500） |
| 2024 | Total Beg. Stks | 105,090 | 105,090 | 本就一致 |
| 2025 | Total Beg. Stks | 104,900 | 100,470 | ✅ 已一致（100,470） |
| 2024 | Loss | 1,245 | 1,175 | ✅ 已一致（1,175） |
| 2024 | Ending Inventories | 104,900 | 100,470 | ✅ 已一致（100,470） |
| 2024 | Total Supply/Distribution | 157,146 | 152,646 | ✅ 已一致 |

### 3.2 Beef 表（已在 2026-02 版消除的差异）

| 年份 |        指标 | 当时 Official | 当时 Post | 现状                                   |
| ---- | ----------: | ------------: | --------- | -------------------------------------- |
| 2025 |  Production |         7,740 | 7,790     | ⚠️ 仍分歧（现 7,790 vs 8,010，值已变） |
| 2025 |     Imports |         3,825 | 3,400     | ⚠️ 仍分歧（现 3,815 vs 3,658）         |
| 2025 | Consumption |        11,547 | 11,171    | ⚠️ 仍分歧（现 11,582 vs 11,644）       |
| 2025 |     Exports |            18 | 19        | ⚠️ 仍分歧（现 23 vs 24）               |
| 2025 |   Slaughter |        50,750 | 51,000    | ⚠️ 仍分歧（现 51,000 vs 51,330）       |

（2026 年字段在 2025-09 版为 "0"（官方未定），2026-02 版起 Official 有了值）

---

## 4. 结论与影响

1. **页面当前展示 = New Post 口径**（psd_raw 与 API 100% 一致），非 USDA Official。
2. **对平衡表有实质影响的差异集中在 2025/2026 两年**：
   - Cattle 维度（期初/奶用/肉用/新生犊牛/屠宰/损失）：2025 的 Calf Crop（+300）、Total Slaughter（+330）、Loss（-40）；2026 的 Loss（-10）
   - Beef 维度（进口/出口/消费）：2025 Imports（-157）、Consumption（+62）；2026 Imports（-250）、Consumption（-210）
   - **2026 进口量差异最大**：Official 3,750 vs 当前 3,200（差 550，psd_raw 已是最新修订值 3,200）
3. **41090（2023 期末育肥公牛）问题已随 2026-02 报告消解**：USDA 已把 2024 Beef Cows Official 修订为 50,000（=Post），两口径一致，不再存在"跳变由口径分歧造成"的争议。
4. 若要展示 Official 口径，需人工从 GAIN 报告录入（API 不提供），建议仅对表 1.1 / 1.2 中标注的字段做配置化覆盖。

---

_数据源：USDA FAS PS&D API（api.fas.usda.gov）+ GAIN 报告 CH2026-0018 / CH2025-0165 PDF 文本提取_
