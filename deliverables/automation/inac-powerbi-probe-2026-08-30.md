# INAC Power BI 通道探测 → 接入 → 数据接续

**日期**：2026-08-30 **范围**：`inac_precios` / `inac_exportacion_destino` 两张 CRIT 表 **结果**：两枚 CRIT 已消除（CRIT → WARN），数据从 2026-05 接续到 2026-07，历史数据零改动

---

## 一句话结论

两张表的原 xlsx 通道随 INAC 2026 改版失效，数据迁进了 Power BI 嵌入看板。新通道**免鉴权纯 HTTP**，口径已与历史数据逐行核对一致，现已在 `uruguay_adapter.py` 中替换死通道，纳入一键更新流程。

---

## 1. 背景

INAC 2026 改版把「价格」与「出口目的国」两块数据从 DIAEUtils xlsx 报表迁进了 Power BI 嵌入看板：

| 表                         | 原通道症状                                   | 库内数据            |
| -------------------------- | -------------------------------------------- | ------------------- |
| `inac_exportacion_destino` | 国家维度报表消失，8 个变体命令全返 0 字节    | 6603 行，停 2026-05 |
| `inac_precios`             | `precios` 命令返 119KB 空壳 xlsx（仅标题行） | 2371 行，停 2026-05 |

---

## 2. 接口结构

INAC 用的是 Power BI **publish-to-web（匿名嵌入）**，页面上是 `<iframe src="https://app.powerbi.com/view?r=<base64>">`。

### 真后端不是 app.powerbi.com

```
❌ https://app.powerbi.com/public/reports/querydata   → 只返 SPA 错误壳 HTML
✅ https://wabi-south-central-us-api.analysis.windows.net
```

这一点是靠 Playwright 拦截浏览器实际请求才定位到的，纯猜 URL 走不通。

### 鉴权：没有

匿名嵌入报告不需要 `Authorization`，不需要 `Cookie`。必需请求头只有三样：

| 头                         | 值                         |
| -------------------------- | -------------------------- |
| `x-powerbi-resourcekey`    | `<reportId>`               |
| `referer`                  | `https://app.powerbi.com/` |
| `requestid` / `activityid` | 随机 UUID                  |

### 端点

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/public/reports/{reportId}/modelsAndExploration` | 报告定义（含 `modelId` 与全部视觉查询） |
| POST | `/public/reports/conceptualschema` | 全模型字段清单，body 须为 `{"ModelIds":[<modelId>]}` |
| POST | `/public/reports/querydata?synchronous=true` | 执行 SemanticQuery 取数 |

### 两个报告的坐标

| 报告          | reportId                               | modelId    |
| ------------- | -------------------------------------- | ---------- |
| Precios       | `22e6775c-0f85-42aa-b844-a3f9bf74a444` | `11897909` |
| Exportaciones | `38a6ef3b-292e-49ed-9269-28fbe48270e5` | `13034085` |

---

## 3. 口径核对（关键）

不能想当然地接续，必须先确认新旧通道是同一口径。

### 3.1 `inac_exportacion_destino`：value = 牛肉出口金额（千 USD）

第一次对比偏差约 60%，一路排查出三个原因：

| 排查项 | 发现 |
| --- | --- |
| `TOTAL` 伪行 | 库内每个月有一条 `TOTAL` 汇总行（值 = 当月各国之和），占总量约 50% |
| 产品口径 | `CumplidoEstadistico` 是**全物种**出口表（牛/羊/马/内脏/副产品）。库内只统计**牛肉** → 必须加 `Nivel 1 == 'CARNE BOVINA'` 过滤 |
| 国家名 | 无需映射 —— PBI 与库内写法**完全一致**（含 `REPÚBLICA POPULAR CHINA`） |

加 `CARNE BOVINA` 过滤并排除 TOTAL 后：

| 年份 | 旧（库内） | 新（Power BI） | 比值       |
| ---- | ---------- | -------------- | ---------- |
| 2022 | 2,633,035  | 2,632,306      | **1.0003** |
| 2023 | 2,108,782  | 2,108,790      | **1.0000** |
| 2024 | 2,095,504  | 2,095,497      | **1.0000** |
| 2025 | 2,748,876  | 2,747,311      | **1.0006** |

逐组 1871 组：`<1%` 占 **95.2%**，中位误差 **0.03%**。

2025 年 TOP10 目的国比值：ESTADOS UNIDOS 1.0028、CHINA 1.0009、PAÍSES BAJOS 1.0003、ITALIA 1.0002、ISRAEL 1.0000……

唯一系统差异是 FRANCIA（旧 27,060 / 新 9,137）—— 新通道把 MAYOTTE（19,294）单列了，属口径细化不是错误。

### 3.2 `inac_precios`：周度 → 月内均值

PBI 是**周度**序列，库内是**月度**。测试三种聚合方式与历史值比对：

| 聚合方式     | <1% 占比                 | 中位误差  |
| ------------ | ------------------------ | --------- |
| **月内均值** | **87.5%**（<5% 占 100%） | **0.35%** |
| 月末值       | 42.8%                    | 1.20%     |
| 月初值       | 30.3%                    | 1.74%     |

**采用月内均值**。重叠 650 组，误差最大 4.6%（2022-09，疑似历史值修订）。

类别映射：PBI 19 个类别 → 库中 10 个 `(categoria, tipo_precio)` 组合。其余 9 个（`Novillo 45 días a levantar`、`en pre-dressing`、`Cordero Campo` 等）在库内无对应口径，**不写入**，避免污染既有语义。

库中另有 4 个组合（`Cuero/USD/Kg`、`Equinos/En pie`、`Novillo Media Res`、`Vaca Media Res`）新通道不提供，历史数据原样保留。

---

## 4. 实现

### 4.1 移除死通道

从 `_PANEL_HTTP_TABLES` 中删除 `EXPO_P1` 与 `PRECIOS` 两项（xlsx 端点已死，只保留可用通道）。

### 4.2 新增 Power BI 通道

在 `uruguay_adapter.py` 新增（与 `_fetch_panel_http` 平级，不引入新抽象层）：

- `_pbi_decode_dsr()` —— dsr 增量编码解码
- `_pbi_querydata()` —— aiohttp 执行查询
- `_fetch_powerbi_precios()` —— 周度 → 月内均值聚合
- `_fetch_powerbi_expo_destino()` —— 牛肉口径国别月度金额
- `_fetch_powerbi()` —— 总入口，`fetch_uruguay` 中第三步调用

Collector 无需改动：`UruguayCollector._TABLES` 已包含这两张表，`fetch_uruguay` 内部接线后自动生效。

### 4.3 两个必须注意的坑

**① dsr 是增量编码，不解会读到残缺数据**

每行的 `C` 数组只含相对上一行**发生变化**的值，`R` 位图标记"沿用上一行"，`Ø` 位图标记 null，字符串列是 `ValueDicts` 里的整数索引。前几行看着正常，后面全错位 —— 很隐蔽。

另外 `dm[0]` 是**列描述符**（只有 `S`），不是数据行，遍历要从 `dm[1]` 开始。

**② `DateSpan` 不能放进 Select**

```
Select: [{"DateSpan": {...}}]  →  CannotProcessSelectExpression
```

必须 join `Fechas` 维表，用它的 `Año` / `Mes Numero` 整数列做分组。

### 4.4 当月数据不写入

INAC 当月数据未结算完整。实测 2026-08 只有 160,914 kUSD，而 07 是 257,267 —— 少 37%，明显是月中期快照。

**规则：只写入严格早于当前月的月份**，次月再补。否则前端会看到假下跌。

### 4.5 采集红线

- 纯增量 `INSERT OR IGNORE`，**绝不 DELETE 整表**
- 两张表都有业务 UNIQUE 约束（`UNIQUE(year,month,pais)` / `UNIQUE(categoria,tipo_precio,year,month)`），重复行自动跳过
- `_insert_rows` 已修：预建业务表（如 `inac_precios`）**没有 `row_hash` 列**，原来会整批以 `no column named row_hash` 全灭。现在用 `PRAGMA table_info` 探测，无该列则不加

### 4.6 成功判定

区分「上游空」与「数据已最新」——本项目历史坑是把插入 0 行笼统记成成功/失败：

```python
candidate, count = await coro_factory(conn, session)
if candidate == 0:   skipped += 1   # 上游真没数据 → 如实记缺口
elif count == 0:     pass           # 全部已存在 → 正常，不计失败
else:                inserted += count
```

---

## 5. 数据接续结果

生产库执行 `fetch_uruguay(full_refresh=False)`，耗时 58.1s，`errors=0`。

### 新增

| 表                         | 新增行  | 数据范围                                                 |
| -------------------------- | ------- | -------------------------------------------------------- |
| `inac_precios`             | 20      | 2026-06、2026-07 各 10 个组合                            |
| `inac_exportacion_destino` | 188     | 2026-06（40 国）、2026-07（39 国）+ 历史月份补位的新小国 |
| 合计                       | **208** |                                                          |

### 完整性（与执行前备份逐行比对）

```
全部 inac_* 表：丢失 = 0
inac_precios          历史改值 = 0  新增 = 20
inac_exportacion_destino  历史改值 = 0  新增 = 188
```

（`inac_exportacion_evolucion` 显示"24 丢 24 增"是 `replace=True` 快照覆盖导致的 row_hash 变化，`(ano, mes)` 集合完全一致，非数据丢失。）

### 值级复核

用修好 dsr 解码后的代码重拉，与已写入行比对：

```
expo     2026-06 起 79 组：  不符 0 组
precios  2026-06 起 20 组：  不符 0 组
历史月份 key 覆盖率：缺失 0 个
```

### 幂等性

重跑一次：`inserted=0 skipped=0 errors=0`，日志显示"670 候选行全部已存在（数据已最新）"。

### 新鲜度

| 表                         | 执行前              | 执行后              |
| -------------------------- | ------------------- | ------------------- |
| `inac_exportacion_destino` | **CRIT** 2026-05-01 | **WARN** 2026-07-01 |
| `inac_precios`             | **CRIT** 2026-05-01 | **WARN** 2026-07-01 |

总 CRIT 数 21 → 19。

WARN 是月度源表的可达最佳状态：月度阈值 `warn=45 / crit=75`，而月度数据日期落在月初、INAC 次月中下旬才发布，60 天属自然下限。同频率的 `inac_exportacion_exportador`（xlsx 通道一直正常）同样是 WARN 2026-07-01 / 60 天 —— **新通道产出与正常通道完全同步**。

---

## 6. 测试

`test_uruguay_adapter_fix.py` 53 passed（新增 5 个用例）：

- `test_migrated_tables_left_xlsx_channel` —— 两表必须不在 `_PANEL_HTTP_TABLES`
- `test_powerbi_channel_configured` —— reportId/modelId/类别映射契约
- `test_pbi_decode_dsr_incremental` —— dsr 增量编码解码（R/Ø 位图 + ValueDicts）
- `test_pbi_decode_dsr_empty` —— 空响应防御
- `test_insert_rows_skips_row_hash_when_column_absent` —— 无 row_hash 列时仍能插入

---

## 7. 遗留问题：周度屠宰直链 404

**新发现，非本次改动引入。**

```
https://www.inac.uy/innovaportal/file/11998/1/evolucion-semanal-de-faena.xlsx  → 404
https://www.inac.uy/innovaportal/file/14989/1/serie-semanal-de-dressing.xlsx    → 200 (3.4MB)
```

影响 `inac_weekly_slaughter_bovinos` / `inac_weekly_slaughter_ovinos` 两张表（各 1128 行，最新 2026-08-15）。

当前状态 **WARN 不是 CRIT**（落后 15 天，阈值 `crit=18`），但直链已死，会持续恶化。

已排查：INAC 首页与 `series-faena` 页面均无 Power BI 引用（屠宰未随本批迁移），页面为 SPA 无静态 xlsx 链接，需 Playwright 渲染才能定位新地址。

**未处理** —— 超出本次范围，等确认后再动。

---

## 8. 归档位置

探测脚本、原始证据、一致性校验脚本已归档至：

```
C:\Users\Scarcity\Desktop\Data-analysis-archive\pbi-probe-2026-08-30\
```

数据库备份：

```
C:\Users\Scarcity\Desktop\Data-analysis-archive\db-backups\cattle_uruguay.db.bak-20260830-100812-before-pbi-channel
```

项目内只保留本报告与巡检快照。
