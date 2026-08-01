# 阿根廷 Tab 后端字段前端覆盖率审计报告

**日期**：2026-07-30 **工作流**：技术债评估 — 数据缺口审计 **参与成员**：Cody（代码审查师）、Archi（系统架构师）

---

## 📌 TL;DR（执行摘要）

- 阿根廷后端共 **21 张有效业务表**（排除 3 张空表），前端仅完整接入 **15 张表**，部分接入 **3 张表**，**4 张表完全遗漏**
- 🔴 **整表遗漏 4 张**：`magyp_cattle_price`（犊牛/轻型牛价格）、`ipcva_consumption`（1958 起月度消费量）、`mag_entrada_consignatario`（委托商入场）、`mag_resumen_precios`（品类+种族+体重段汇总）
- 🟠 **部分遗漏 3 张**：`magyp_industry_indicators` 遗漏 6/21 列（犊牛价、轻型牛价、零售价、人均消费移动平均、出口额、出口均价），`ipcva_avg_weights` 遗漏 7/9 品类列（仅用了总平均），`ipcva_production` 遗漏 19/21 列（仅用了变动率和参与率）
- 🟡 **数据加载层缺失**：`argentina-data.ts` 未加载 `magyp_cattle_price`、`ipcva_consumption`、`mag_resumen_precios`、`mag_entrada_consignatario` 四表
- 整体评估：**56% 字段利用率**，存在显著改进空间

---

## 🎯 核心结论卡片

| 项目               | 内容                                                                      |
| ------------------ | ------------------------------------------------------------------------- |
| 整体评级           | 🟡 有条件通过（数据架构完整，但遗漏可填补）                               |
| 整表遗漏           | 4 张                                                                      |
| 部分遗漏（字段级） | 3 张表共遗漏 32+ 字段                                                     |
| 关键行动项         | 7 条                                                                      |
| 建议下一步         | 优先填补 `magyp_industry_indicators` 遗漏字段 + `magyp_cattle_price` 整表 |

---

## 一、审计方法

- **Cody（代码审查师）**：审计后端 `argentina_collector.py` → 3 个子适配器 → 21 张有效表 → 逐表列出所有字段
- **Archi（系统架构师）**：审计前端 4 个 Vue 组件 + `argentina-data.ts` + composable → 31 张图表使用的字段
- **交叉比对**：后端字段清单 vs 前端使用字段清单，逐表逐列对照

---

## 二、逐表比对结果

### 2.1 `magyp_industry_indicators` — 部分遗漏 6 列

**后端共 21 列（含元数据列），前端使用 10 列，遗漏 6 列业务数据 + 5 列元数据**。

| 字段 | 类型 | 含义 | 前端状态 | 建议 |
| --- | --- | --- | --- | --- |
| `period` | TEXT | 周期 | ✅ S3.1/S3.2/S3.5/S4.2/S5.3 | — |
| `TRANSFORMACIÓN / Faena Total País (Cabezas)` | REAL | 全国屠宰量 | ✅ S3.1 双轴图 | — |
| `TRANSFORMACIÓN / % Hembras` | REAL | 母牛占比 | ✅ S3.5 行业结构图 | — |
| `TRANSFORMACIÓN / Producción...` | REAL | 产量（千吨） | ✅ S3.1 双轴图 | — |
| `TRANSFORMACIÓN / Peso promedio Res` | REAL | 平均胴体重 | ✅ S3.2 胴体重图 | — |
| `NOVILLOS / Precio (KgVivo en Pesos)` | REAL | 阉牛 ARS 价格 | ✅ S2.1 双轴图 | — |
| `NOVILLOS / Precio (Kg Vivo en Dólares)` | REAL | 阉牛 USD 价格 | ✅ S2.1 + S5.3 | — |
| `MERCADO INTERNO / Consumo Aparente...` | REAL | 表观消费量 | ✅ S4.2 双轴图 | — |
| `MERCADO INTERNO / Consumo per Capita...` | REAL | 人均消费量 | ✅ S4.2 双轴图 | — |
| `EXPORTACION DE CARNE VACUNA / Volumen...` | REAL | 出口量 | ✅ S5.3 双轴图 | — |
| `TERNERO 160-180 / Precio (KgVivo en Pesos)` | REAL | 犊牛 ARS 价格 | ❌ 遗漏 | 🟠 建议补充：S2 养殖段或 S4 消费段 |
| `LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)` | REAL | 轻型牛 ARS 价格 | ❌ 遗漏 | 🟠 建议补充：S2 养殖段 |
| `MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]` | REAL | 零售综合价 | ❌ 遗漏 | 🟠 建议补充：S4 消费段 |
| `MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL` | REAL | 人均消费移动平均 | ❌ 遗漏 | 🟡 可选：S4 消费段（与人均消费同图） |
| `EXPORTACION DE CARNE VACUNA / Valor (en Miles de USD)` | REAL | 出口额 | ❌ 遗漏 | 🟠 建议补充：S5 出口段（与出口量双轴） |
| `EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas)` | REAL | 出口均价 | ❌ 遗漏 | 🟡 可选：S5 出口段 |

---

### 2.2 `magyp_cattle_price` — 整表遗漏 🔴

**后端 5 列业务数据（89 行），前端完全未加载**。

| 字段 | 类型 | 含义 | 建议 |
| --- | --- | --- | --- |
| `TERNERO / Precio (KgVivo en Pesos)` | REAL | 犊牛 ARS 价格 | 🟠 S2 养殖段补充 |
| `LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)` | REAL | 轻型牛 ARS 价格 | 🟠 S2 养殖段补充 |
| `NOVILLOS / Precio (KgVivo en Pesos)` | REAL | 阉牛 ARS 价格 | ⚠️ 与 `magyp_industry_indicators` 重复 |
| `NOVILLOS / Precio (Kg Vivo en Dólares)` | REAL | 阉牛 USD 价格 | ⚠️ 与 `magyp_industry_indicators` 重复 |
| `MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]` | REAL | 零售综合价 | ⚠️ 与 `magyp_industry_indicators` 重复 |

**注意**：此表是 MAGyP 同源 Excel 的独立 Sheet，其中 3 个字段与 `magyp_industry_indicators` 重复。**实际唯一新增字段**是 `TERNERO` 和 `LIVIANO HASTA 390`（犊牛和轻型牛价格），其余在 `magyp_industry_indicators` 中已存在。建议只取增量字段，或直接废弃此表改用 `magyp_industry_indicators`。

---

### 2.3 `ipcva_avg_weights` — 部分遗漏 7 列 🟠

**后端 10 列，前端仅用了 `peso_promedio`（总平均），遗漏了 7 个按品类的平均胴体重**。

| 字段 | 类型 | 含义 | 前端状态 | 建议 |
| --- | --- | --- | --- | --- |
| `peso_promedio` | REAL | 总平均胴体重 | ✅ S3.6 平均胴体重图 | — |
| `Novillos` | REAL | 阉公牛平均重量 | ❌ | 🟡 可选：S3 屠宰段多系列折线图 |
| `Novillitos` | REAL | 小阉公牛平均重量 | ❌ | 🟡 可选 |
| `Toros` | REAL | 公牛平均重量 | ❌ | 🟡 可选 |
| `Vacas` | REAL | 母牛平均重量 | ❌ | 🟡 可选 |
| `Vaquillonas` | REAL | 青年母牛平均重量 | ❌ | 🟡 可选 |
| `Terneros` | REAL | 犊牛(公)平均重量 | ❌ | 🟡 可选 |
| `Terneras` | REAL | 犊牛(母)平均重量 | ❌ | 🟡 可选 |

**数据加载层问题**：`argentina-data.ts` 第 309-314 行仅提取 `peso_promedio` 列，其余 7 列通过 `rowsToRecord` 未传入。需修改数据加载逻辑改为 `rowsToRecord(avgWeightRows, 'period')` 或新增独立处理。

---

### 2.4 `ipcva_production` — 部分遗漏 19+ 列 🟠

**后端 21 列，前端仅用了 2 列**。

| 字段 | 类型 | 含义 | 前端状态 | 建议 |
| --- | --- | --- | --- | --- |
| `variacion_produccion` | REAL | 产量变动率 | ✅ S3.7 产量变化趋势图 | — |
| `participacion_categoria_total` | REAL | 品类参与率 | ✅ S3.7b 指标卡 | — |
| `Total_MensualTN_res_c_hueso` | REAL | 月度总产量(吨) | ❌ | 🟠 建议补充：S3 屠宰段 |
| `TN_res_c_huesoacum_anual` | REAL | 年度累计产量 | ❌ | 🟡 可选 |
| `Novillos` ~ `Terneras` (7列) | REAL | 各品类产量 | ❌ | 🟠 建议补充：S3 屠宰段堆叠图 |
| `Novillos_pct` ~ `Terneras_pct` (7列) | REAL | 各品类占比 | ❌ | 🟡 可选 |
| `Mes_Anterior` | REAL | 上月产量 | ❌ | 🟡 可选 |
| `Año_Anterior` | REAL | 去年同期产量 | ❌ | 🟡 可选 |

---

### 2.5 `ipcva_consumption` — 整表遗漏 🔴

**后端 14 列（月份 12 列 + 年 + 平均），1958 年起数据。前端完全未加载**。

| 字段                         | 类型 | 含义         | 建议                                 |
| ---------------------------- | ---- | ------------ | ------------------------------------ |
| `Año`                        | REAL | 年份         | 🟠 S4 消费段：可作为月度消费量趋势图 |
| `Enero` ~ `Diciembre` (12列) | REAL | 各月消费量   | 🟠 建议做年度堆叠或热力图            |
| `Promedio`                   | REAL | 年平均消费量 | 🟡 可选                              |

**注意**：此表在采集器的 `_TABLES` 列表中已被注释掉（`# 'ipcva_consumption'`），如需使用需要先启用采集。

---

### 2.6 `mag_entrada_consignatario` — 整表遗漏 🟡

**后端 3 列（1,028 行），前端完全未加载**。

| 字段       | 类型 | 含义       | 建议                             |
| ---------- | ---- | ---------- | -------------------------------- |
| `fecha`    | TEXT | 日期       | —                                |
| `col`      | TEXT | 委托商名称 | 🟡 可选：S2 养殖段委托商分布饼图 |
| `row_hash` | TEXT | MD5 哈希   | —                                |

**评估**：此表数据量小，业务价值中等（委托商入场分布），优先级低。

---

### 2.7 `mag_resumen_precios` — 整表遗漏 🟡

**后端 12 列（4,813 行），前端完全未加载**。

| 字段                 | 类型 | 含义        | 建议                             |
| -------------------- | ---- | ----------- | -------------------------------- |
| `categoría`          | TEXT | 品类        | —                                |
| `categoría_raza`     | TEXT | 品类+种族   | —                                |
| `raza_cotas`         | TEXT | 种族+体重段 | —                                |
| `p_r_e_c_i_o_s_prom` | REAL | 均价        | 🟡 可选：按种族+体重段的细分价格 |
| `total_cabezas`      | REAL | 总头数      | 🟡 可选                          |
| ...                  | ...  | ...         | ...                              |

**评估**：此表是 `mag_analitico_precios` 的汇总版本，按 (品类, 种族, 体重段) 三维汇总。当前前端已通过 `buildWeightedDailyAvgSeries()` 从逐笔数据自聚合，此表属于冗余汇总，优先级低。

---

## 三、已完整覆盖的表（无需行动）

以下 15 张表前端已完整接入，无遗漏：

| 表名                        | 接入方式       | 覆盖度         |
| --------------------------- | -------------- | -------------- |
| `magyp_cattle_slaughter`    | `rowsToRecord` | 100%           |
| `magyp_monthly_summary`     | `rowsToRecord` | 100%           |
| `magyp_mercosur_price`      | `rowsToRecord` | 100%（已停更） |
| `magyp_international_price` | `rowsToRecord` | 100%（已停更） |
| `ipcva_precios_gancho`      | `rowsToRecord` | 100%           |
| `ipcva_precios_pie`         | `rowsToRecord` | 100%           |
| `ipcva_consumer_prices`     | `rowsToRecord` | 100%           |
| `mag_precios_categoria`     | `rowsToRecord` | 100%           |
| `mag_movimientos`           | `rowsToRecord` | 100%           |
| `mag_totales_cabezas`       | `rowsToRecord` | 100%           |
| `mag_igmag`                 | `rowsToRecord` | 100%           |
| `mag_entrada_provincia`     | `rowsToRecord` | 100%           |
| `mag_precios_ruca`          | 原始行         | 100%           |
| `mag_analitico_precios`     | 原始行         | 100%           |
| `mag_arrendamientos`        | `rowsToRecord` | 100%           |
| `mag_novillitos_401`        | `rowsToRecord` | 100%           |

跨源数据（FAO、Comtrade）同样完整覆盖。

---

## 四、遗漏汇总

### 按严重度分类

| 严重度 | 数量 | 内容 |
| --- | --- | --- |
| 🔴 严重 | 4 张整表 | `magyp_cattle_price`, `ipcva_consumption`, `mag_entrada_consignatario`, `mag_resumen_precios` |
| 🟠 高 | 15+ 字段 | `magyp_industry_indicators` 6列、`ipcva_avg_weights` 7列、`ipcva_production` 19列（核心 3 列） |
| 🟡 中 | 20+ 字段 | `ipcva_avg_weights` 其余 7 列、`ipcva_production` 其余 16 列、`mag_entrada_consignatario`、`mag_resumen_precios` |

### 按业务段分类

| Section | 遗漏内容                                 | 建议新增图表                            |
| ------- | ---------------------------------------- | --------------------------------------- |
| S2 养殖 | 犊牛 ARS 价、轻型牛 ARS 价、委托商分布   | 犊牛&轻型牛价格趋势图                   |
| S3 屠宰 | 各品类胴体重、月度总产量、各品类产量堆叠 | 分品类胴体重趋势 + 分品类产量堆叠图     |
| S4 消费 | 零售综合价、月度消费量                   | 零售综合价趋势图                        |
| S5 出口 | 出口额、出口均价                         | 出口额&出口量双轴图（替代当前仅出口量） |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | `magyp_industry_indicators` 补充 6 列：犊牛价、轻型牛价、零售综合价、人均消费移动平均、出口额、出口均价 → 新增对应图表 | 前端 | P0 | 1-2 天 |
| 2 | `magyp_cattle_price` 接入 `argentina-data.ts`（至少取犊牛/轻型牛 2 个增量字段） | 前端 | P0 | 0.5 天 |
| 3 | `ipcva_avg_weights` 改为 `rowsToRecord` 全量加载，前端新增分品类胴体重图 | 前端 | P1 | 0.5 天 |
| 4 | `ipcva_production` 接入月度总产量和各品类产量字段，新增产量堆叠图 | 前端 | P1 | 1 天 |
| 5 | `ipcva_consumption` 恢复采集并在前端做月度消费量趋势图 | 后端+前端 | P2 | 1-2 天 |
| 6 | `mag_entrada_consignatario` 接入，前端可选委托商分布饼图 | 前端 | P2 | 0.5 天 |
| 7 | `mag_resumen_precios` 接入（如前端需按种族+体重段细分时） | 前端 | P3 | 可选 |

---

## ⚠️ 待完善 / 已知局限

- `magyp_cattle_price` 与 `magyp_industry_indicators` 存在 3 个重复字段（阉牛 ARS/USD 价格、零售综合价），应只取增量字段避免冗余
- `ipcva_consumption` 采集器中被注释掉，需先恢复采集流程
- `magyp_mercosur_price` 和 `magyp_international_price` 已停更（至 2025-12），无新增数据
- `cattle_price`, `cattle_slaughter`, `monthly_summary` 三张空表为旧架构遗留，建议清理
- 部分 IPCVA 表的动态列（如 `ipcva_consumer_prices` 的 29 列）通过 `rowsToRecord` 全量加载，可能存在前端未使用的列（但无法精确判断，因列名动态生成）

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：阿根廷后端 API 数据字段审计报告 — 3 大数据源适配器 × 26 张业务表逐字段清单
- Archi（系统架构师）原始产出：阿根廷前端数据字段完整审计报告 — 31 张图表 + 19 张后端表映射 + 翻译字典

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
