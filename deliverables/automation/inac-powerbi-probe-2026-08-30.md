# INAC Power BI 通道：探测 → 接入 → 数据接续

**日期**：2026-08-30 **范围**：`inac_precios` / `inac_exportacion_destino` / 周度屠宰两张表 **结果**：两枚 CRIT 已消除（CRIT → WARN）；周度屠宰 WARN → OK；CRIT 总数 21 → 19

---

## 一句话结论

INAC 2026 改版后，三处数据的原 xlsx / 直链通道失效，数据迁进了 Power BI 嵌入看板。新通道**免鉴权纯 HTTP**，口径已与历史数据逐行核对一致，现已在 `uruguay_adapter.py` 中替换死通道，纳入一键更新流程。

---

## 1. 背景

| 表 | 原通道症状 | 库内数据 |
| --- | --- | --- |
| `inac_exportacion_destino` | 国家维度报表消失，8 个变体命令全返 0 字节 | 6603 行，停 2026-05 |
| `inac_precios` | `precios` 命令返 119KB 空壳 xlsx（仅标题行） | 2371 行，停 2026-05 |
| `inac_weekly_slaughter_bovinos` / `_ovinos` | 周度 xlsx 直链 404（file id 11998 下线） | 各 1128 行，停 2026-08-15 |

顺带查清了 INAC 的**全部 10 个 Power BI 报告**（见 §7），不止这两个。

---

## 2. 接口结构

INAC 用的是 Power BI **publish-to-web（匿名嵌入）**，页面上是 `<iframe src="https://app.powerbi.com/view?r=<base64>">`，`r` 解 base64 得 `{k: reportId, t: tenantId, c: clusterNum}`。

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

### 已接入报告的坐标

| 报告             | reportId                               | modelId    |
| ---------------- | -------------------------------------- | ---------- |
| Precios          | `22e6775c-0f85-42aa-b844-a3f9bf74a444` | `11897909` |
| Exportaciones    | `38a6ef3b-292e-49ed-9269-28fbe48270e5` | `13034085` |
| Informe de Faena | `96710096-e272-42a9-a033-99e713d71135` | `12204277` |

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

### 3.3 周度屠宰：只取牛/羊

`Informe de Faena` 报告覆盖**全物种**（牛/羊/猪/禽/马）。第一次按周总量对比，中位误差 0.9175 —— 新值大 20 倍，原因是混进了禽类（乌拉圭周屠宰禽类几十万头）。

加 `Especie ∈ {Bovinos, Ovinos}` 过滤后：

| 对比口径      | 重叠    | <1%   | <5%   | 中位误差   |
| ------------- | ------- | ----- | ----- | ---------- |
| 按 (周, 品类) | 1876 组 | 88.3% | 94.3% | **0.0000** |
| 按周总头数    | 188 周  | 89.4% | 97.3% | **0.0000** |

周定义与库内一致：周日起、周六止。品类映射一一对应：

```
Bovinos: Novillo→novillos  Vaca→vacas  Vaquillona→vaquillonas  Terneros→terneros  Toros→toros
Ovinos:  Borregos→borregos  Capones→capones  Carneros→carneros  Corderos→corderos  Ovejas→ovejas
```

新通道只覆盖 **2023-01 起**（190 周），库内从 2005 起，历史周原样保留。

---

## 4. 实现

### 4.1 移除死通道

- 从 `_PANEL_HTTP_TABLES` 删除 `EXPO_P1` 与 `PRECIOS` 两项
- 从 `_WEEKLY_XLSX_TABLES` 删除周度屠宰两条（只保留仍可用的 dressing 直链）

### 4.2 新增 Power BI 通道

在 `uruguay_adapter.py` 新增（与 `_fetch_panel_http` 平级，不引入新抽象层）：

- `_pbi_decode_dsr()` —— dsr 增量编码解码
- `_pbi_querydata()` —— aiohttp 执行查询
- `_fetch_powerbi_precios()` —— 周度 → 月内均值聚合
- `_fetch_powerbi_expo_destino()` —— 牛肉口径国别月度金额
- `_fetch_powerbi_weekly_slaughter()` —— 周度屠宰头数（牛/羊各 5 品类）
- `_fetch_powerbi()` —— 总入口，`fetch_uruguay` 中第三步调用

Collector 无需改动：`UruguayCollector._TABLES` 已包含这些表，`fetch_uruguay` 内部接线后自动生效。

### 4.3 六个必须注意的坑

**① dsr 是增量编码，不解会读到残缺数据**

每行的 `C` 数组只含相对上一行**发生变化**的值，`R` 位图标记"沿用上一行"，`Ø` 位图标记 null，字符串列是 `ValueDicts` 里的整数索引。前几行看着正常，后面全错位 —— 很隐蔽。

另外 `dm[0]` 是**列描述符**（只有 `S`），不是数据行，遍历要从 `dm[1]` 开始。

**② `DateSpan` 不能放进 Select**

```
Select: [{"DateSpan": {...}}]  →  CannotProcessSelectExpression
```

必须 join 日期维表（`Fechas` / `Calendario`），用它的 `Año`/`Mes Numero` 或 `SemanaFchIni`/`SemanaFchFin` 列。

**③ 度量必须用 `Measure` 引用，不能用 `Column`**

`Medidas.Cabezas` 是度量不是列：

```python
{"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "Cabezas"}}
```

用 `Column` 会报 `CouldNotResolveSemanticQueryDefinition`。

**④ 响应前几行是层级小计，周维度为 None，必须丢弃**

否则会得到一堆 `(None, None, especie, categoria, valor)` 的垃圾行。

**⑤ 时间戳必须按 UTC 转换**

```python
datetime.fromtimestamp(v / 1000, tz=timezone.utc)
```

用本地时区会偏移 8 小时。库内历史行是 UTC 午夜（`2026-08-09 00:00:00`），偏移后已存在的周会被当成新周**重复插入**（实测多插了 189 周）。

**⑥ 空 dict 是 falsy**

```python
if not bucket or not col:   # ❌ bucket={} 时恒为真，第一条数据永远填不进去
if bucket is None or not col:   # ✅
```

### 4.4 当月数据不写入（precios / expo_destino）

INAC 当月数据未结算完整。实测 2026-08 只有 160,914 kUSD，而 07 是 257,267 —— 少 37%，明显是月中期快照。

**规则：只写入严格早于当前月的月份**，次月再补。否则前端会看到假下跌。

周度屠宰不需要这个规则 —— 上游没出数据的周（如 2026-08-23 那周只有禽类）根本不会返回牛羊行，自然跳过。

### 4.5 采集红线

- 纯增量 `INSERT OR IGNORE`，**绝不 DELETE 整表**
- 三张表都有业务键：出口 `UNIQUE(year,month,pais)`、价格 `UNIQUE(categoria,tipo_precio,year,month)`
- 周度屠宰表**没有 UNIQUE 约束**，只靠 `row_hash` 去重 → 额外加了 `(start_date, end_date)` 预检，避免上游修订同一周数值时插入重复行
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

生产库执行 `fetch_uruguay(full_refresh=False)`，耗时 62.5s，`errors=0`。

### 新增

| 表 | 新增 | 数据范围 |
| --- | --- | --- |
| `inac_precios` | 20 行 | 2026-06、2026-07 各 10 个组合 |
| `inac_exportacion_destino` | 188 行 | 2026-06（40 国）、2026-07（39 国）+ 历史月份补位的新小国 |
| `inac_weekly_slaughter_bovinos` | 1 周 | 2026-08-16 ~ 2026-08-22（36,972 头） |
| `inac_weekly_slaughter_ovinos` | 1 周 | 2026-08-16 ~ 2026-08-22（1,106 头） |

### 完整性（与执行前备份逐行比对）

```
全部 inac_* 表：                     丢失 = 0
inac_precios                历史改值 = 0  新增 = 20
inac_exportacion_destino    历史改值 = 0  新增 = 188
inac_weekly_slaughter_bovinos  历史改值 = 0  新增 = 1 周
inac_weekly_slaughter_ovinos   历史改值 = 0  新增 = 1 周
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

| 表                              | 执行前              | 执行后              |
| ------------------------------- | ------------------- | ------------------- |
| `inac_exportacion_destino`      | **CRIT** 2026-05-01 | **WARN** 2026-07-01 |
| `inac_precios`                  | **CRIT** 2026-05-01 | **WARN** 2026-07-01 |
| `inac_weekly_slaughter_bovinos` | **WARN** 2026-08-15 | **OK** 2026-08-22   |

CRIT 21 → 19，OK 23 → 24。

月度表的 WARN 是可达最佳状态：月度阈值 `warn=45 / crit=75`，而月度数据日期落在月初、INAC 次月中下旬才发布，60 天属自然下限。同频率的 `inac_exportacion_exportador`（xlsx 通道一直正常）同样是 WARN 2026-07-01 / 60 天 —— **新通道产出与正常通道完全同步**。

---

## 6. 测试

`test_uruguay_adapter_fix.py` 54 passed（新增 6 个用例）：

- `test_migrated_tables_left_xlsx_channel` —— 两表必须不在 `_PANEL_HTTP_TABLES`
- `test_weekly_xlsx_channel_only_alive` —— 周度屠宰必须不在 `_WEEKLY_XLSX_TABLES`
- `test_powerbi_channel_configured` —— 三个 reportId/modelId + 价格与屠宰的类别映射契约
- `test_pbi_decode_dsr_incremental` —— dsr 增量编码解码（R/Ø 位图 + ValueDicts）
- `test_pbi_decode_dsr_empty` —— 空响应防御
- `test_insert_rows_skips_row_hash_when_column_absent` —— 无 row_hash 列时仍能插入

---

## 7. INAC 全部 Power BI 报告清单

排查周度屠宰时用 Playwright 全站爬了一遍，拿到 10 个报告（页面在 `/innovaportal/v/XXXXX/37/innova.bs/` 下，与旧的 `/innovaportal/v/11787/3/innova.front/` 是两套 URL —— 这是最初误判"屠宰没迁 Power BI"的原因）。

| 页面 | reportId | 状态 |
| --- | --- | --- |
| `precios-de-hacienda-bovinos-y-ovinos` | `22e6775c-0f85-42aa-b844-a3f9bf74a444` | ✅ 已接入（`inac_precios`） |
| `exportaciones` | `38a6ef3b-292e-49ed-9269-28fbe48270e5` | ✅ 已接入（`inac_exportacion_destino`） |
| `informe-de-faena` | `96710096-e272-42a9-a033-99e713d71135` | ✅ 已接入（周度屠宰） |
| `precios-al-publico` | `45b62431-d50e-41ff-8dd7-b48828488d3f` | ✅ 已接入（`inac_precios_publico`） |
| `precios-de-hacienda-equinos` | `61cf5dd9-f435-4083-9e45-47a03a8c0d38` | ✅ 已接入（`inac_precios_equinos`） |
| `relacion-hacienda_exportacion---rhe-bovinos` | `c3c73364-23df-44a0-a0e7-9121aaacd9fe` | ✅ 已接入（`inac_rhe_bovinos`） |
| `relacion-hacienda_exportacion---rhe-ovinos` | `1bf61f0f-e7b8-410d-b9f3-19b78dcc8b19` | ✅ 已接入（`inac_rhe_ovinos`） |
| `precios-de-carne-bovina-y-ovina-al-minorista` | `79ee10ed-f6ec-4f41-9065-527dd607fec1` | ✅ 已接入（`inac_precios_minorista`） |
| `precio-del-cuero-fresco` | `48223998-50d3-4989-9238-31f1f273468b` | ✅ 已接入（`inac_precios_cuero`） |
| `exportacion-de-ganado-en-pie` | `6f1d40c2-76fd-4168-89de-13519d0821d1` | ✅ 已接入（`inac_exportacion_ganado_en_pie`） |

tenantId 统一为 `77122d3b-161a-40da-93a5-fe87229d6ee0`，cluster 4。

**10 个 INAC Power BI 报告现已全部接入**（2026-08-30，commit `655da1c5`）。最后 7 个原本无对应表，本次新建 7 张表并接入 `_fetch_powerbi` 循环 + `uruguay_collector._TABLES` 注册，属覆盖扩展。

**死通道排查过程**：周度屠宰直链 404 后，依次试过 sitemap（404）、robots（404）、Wayback（无快照）、DIAEUtils 12 个周度命令变体（全返 0 字节）、Playwright 渲染 `series-faena` 页面（需登录，只有"忘记密码"链接），最后靠全站爬取才找到 `informe-de-faena` 报告。

---

## 8. 归档位置

```
C:\Users\Scarcity\Desktop\Data-analysis-archive\pbi-probe-2026-08-30\
├── （32 个探测脚本与原始证据，两表部分）
└── weekly-faena\          （14 个周度屠宰排查脚本）
```

数据库备份：

```
C:\Users\Scarcity\Desktop\Data-analysis-archive\db-backups\
├── cattle_uruguay.db.bak-20260830-100812-before-pbi-channel
└── cattle_uruguay.db.bak-20260830-105935-before-weekly-pbi
```

项目内只保留本报告与巡检快照。

---

## 9. 扩展覆盖：剩余 7 个 PBI 报告接入（2026-08-30 晚）

用户选定「扩展 INAC 覆盖」——新建 7 张表 + 前端接线（覆盖扩展，非修复）。

### 9.1 新表 ↔ 报告映射（reportId / modelId）

| 新表 | reportId | modelId | 实体 / 口径 |
| --- | --- | --- | --- |
| `inac_precios_publico` | `45b62431-d50e-41ff-8dd7-b48828488d3f` | 2776531 | `preciospbi`：IPC/IPCa/IPCb/IPCp 月度指数 |
| `inac_precios_equinos` | `61cf5dd9-f435-4083-9e45-47a03a8c0d38` | 12229107 | `SIMFaenaCV` + 度量 `$/Kg en pie`（ParametroPeso≥380） |
| `inac_rhe_bovinos` | `c3c73364-23df-44a0-a0e7-9121aaacd9fe` | 12355998 | `Hoja1`：活牛 RHE 周度（Fecha Hasta epoch，2005 起） |
| `inac_rhe_ovinos` | `1bf61f0f-e7b8-410d-b9f3-19b78dcc8b19` | 12454384 | `BDD mensual`：羊/牛 RHE 月度（USD/kg） |
| `inac_precios_cuero` | `48223998-50d3-4989-9238-31f1f273468b` | 815278 | `Datos`：鲜皮 USD/Kg 月度 |
| `inac_exportacion_ganado_en_pie` | `6f1d40c2-76fd-4168-89de-13519d0821d1` | 12284169 | `Aduana`：活畜出口（海关，按品类聚合，Especie=BOVINOS） |
| `inac_precios_minorista` | `79ee10ed-f6ec-4f41-9065-527dd607fec1` | 12228993 | `DJUA Mensual`：零售肉价（按品类/币种） |

### 9.2 顺带修复的两个适配器 bug（与 7 表同源，已一并修）

1. **西语逗号 = 十进制**（非千分位）。`_pbi_num` 原 `replace(",","")` 把 `'5,685'` 当千分位 → 值膨胀 1000×（rhe_ov novillo 实测 5685 应为 5.685）。改为 `replace(",",".")`。
2. **动态建表列类型**。`_ensure_table_dynamic` 原把所有数值列建为 `REAL`，导致 `year`/`month`/`week` 与既有 `inac_*` 表（`INTEGER`）口径不符。改为 `int→INTEGER`、`float→REAL`。

### 9.3 幂等约定

新表 row_dict **故意不含 `scraped_at`**，使 `row_hash = md5(sorted(row.items()))` 稳定，`INSERT OR IGNORE` 跨轮幂等（既有 `inac_precios`/`inac_exportacion_destino` 因历史原因使用业务键）。当月/当周数据按采集红线跳过（INAC 未结算完整）。

### 9.4 验证

- 生产库应用 `inserted=3206`：publico 432 / equinos 18 / rhe_bov 1128 / rhe_ov 186 / cuero 318 / ganado 308 / minorista 816。列名正确（`year INTEGER` 等，无数字列名）。
- 新增离线测试 `test_uruguay_adapter_expand_pbi.py`（12 用例，mock `_pbi_querydata` 不触网）：初 7 失败 → 根因在测试自身（PRAGMA `d[0]`=cid 误当列名、`rhe-bov` 容差 1e-9 严于 6 位舍入、mock「小计/当周」行的 drop 条件与 adapter 实际逻辑不符），修测试后 12 passed。ruff(check+format)+check-new-any 全绿后提交 `655da1c5`。
- 回归：`test_uruguay_adapter_fix.py` 54 + `test_collectors.py` 9 全过。

### 9.5 前端

- **数据层自动可见**：后端 `SELECT name FROM sqlite_master` 动态枚举 + 前端 `SKIP_TABLES` 黑名单不含这 7 表 → 自动出现在 `/sources/uruguay` 且可被拉取。
- **图表不会自动渲染**：`extractors-core.ts` 按表名硬编码引用（如 `tblR(tables,'inac_precios')`），需逐表补 extractor 才会出图。是否做 7 张图属后续覆盖扩展，非必需。

### 9.6 备份与归档

- DB 备份：`db-backups/cattle_uruguay.db.bak-20260830-123946-before-pbi-expand`
- 扩展探测脚本：`Data-analysis-archive/pbi-probe-expand-2026-08-30/`（校验后从项目删）
