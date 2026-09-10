# 四国（墨/巴/日/韩）牛类补充数据源调研（补充篇）

> 生成时间：2026-09-08背景：在 `cattle-global-4country-datasources-2026-09-08.md`（主篇）之外，用户要求再搜一轮"其他可接的 API/CSV 牛类源"。⚠️ **重要说明**：本轮联网搜索工具（WebSearch/WebFetch）在生成时持续返回后端故障，以下条目来自模型训练知识库中的已知官方门户，**具体端点 URL、是否需 API key、字段精度均标注「需联网核实」**。工具恢复后建议逐条实测。

---

## 一、跨国/国际机构源（一次性覆盖全部 4 国，强烈建议）

### 1. USDA FAS · PSD Online（Production, Supply & Distribution）

- **覆盖**：墨西哥、日本、韩国（均有完整 PSD 行）；巴拉圭行较薄（仅汇总级），但仍有 cattle meat 项。
- **数据**：牛胴体肉产量、期初/期末库存、进口、出口、消费量（年度，部分季度）。
- **接口**：
  - 网页端下载（CSV/Excel）：`apps.fas.usda.gov/psdonline/`（「Download」→ 自选国家/商品/年份）。
  - **PSD Online API**：FAS 提供 RESTful 接口（需免费注册获取 token，具体 endpoint 需联网核实）。
- **价值**：与现有 UN Comtrade 贸易流**互补**——补上「产量/消费/库存」三块，日本/韩国缺口尤其明显。
- **置信度**：高（机构真实存在）。**需核实**：API 注册地址与 token 申请流程、牛胴体肉的 commodity code。

### 2. FAOSTAT（粮农组织）批量下载 / API

- **覆盖**：全部 4 国，且时间序列长（1961 起）。
- **数据**：`Meat, cattle`（牛胴体肉产量）、`Live animals`（活牛存栏/屠宰）、`Trade` 牛类进出口、`Production` 活重产量。
- **接口**：
  - 批量 ZIP/CSV：`bulks-faostat.fao.org/production/`（按 domain 下载，如 `Production_LivestockPrimary.zip`、`Trade_DetailedTradeMatrix.zip`）。
  - API：`api-production.fao.org/swq-api/collections` 之类 GraphQL/REST（**endpoint 与鉴权需联网核实**）。
- **价值**：**真实 FAOSTAT 数据**可正式替换当前 `mexico_slaughter`/`paraguay_slaughter` 的"FAOSTAT 占位/种子"——之前代码里那是占位，并非真实拉取。这是墨/巴"真实源未接"问题的最省事解法。
- **置信度**：高。**需核实**：当前 FAOSTAT 是否仍提供免 key 批量下载、CSV 列结构。

### 3. OIE / WOAH · WAHIS（动物卫生）

- **覆盖**：全球，含 4 国。
- **数据**：口蹄疫、牛结节疹等 **疫病事件/疫苗接种**（非产量，但影响供给预期）。
- **接口**：`woah.org/what-we-do/animal-health-and-welfare/access-world-animal-health-information-system/` 提供 CSV/API 导出。
- **价值**：作为风险因子补充，非主量价数据。置信度中高，**需核实** API 是否对公众开放。

---

## 二、墨西哥 —— 补充/替代源

| 源 | 类型 | 可补字段 | 备注 |
| --- | --- | --- | --- |
| **INEGI**（国家统计地理所）开放 API | API/CSV | 农业普查存栏基线、畜牧产值 | `inegi.org.mx/servicios/api_indicadores.html`（需免费 token）。与 SIAP 互补，提供普查级存栏。置信度高，**需核实** 牛类指标 code。 |
| **SIAP「Cierre de la producción pecuaria」年度结** | Excel/CSV 下载 | 分畜种存栏、屠宰、胴体重、产值 | 主篇已提 SIACON；此为 SIAP 年度汇总公报，含完整胴体重（替占位）。置信度高。 |
| **SADER / Gob.mx 开放数据** | CSV | 畜牧业补贴、产区分布 | 次级，作背景。 |
| **USDA FAS GAIN（墨西哥 attaché 报告）** | PDF/Excel 下载 | 产量/贸易展望 | 非 API，但数据权威，可半自动解析。 |

---

## 三、巴拉圭 —— 补充/替代源

| 源 | 类型 | 可补字段 | 备注 |
| --- | --- | --- | --- |
| **DGEEC / INE Paraguay**（国家统计局）农业调查 | CSV/报表 | 畜牧普查存栏、农户数 | `dgeec.gov.py`；国家开放数据经 `datos.gov.py`（主篇已提 MAG，DGEEC 是另一权威源）。**需核实** 是否有机器可读 CSV。 |
| **BCP（巴拉圭中央银行）** agro 统计 | CSV/Excel | 畜牧产值（国民经济口径） | 次级宏观，补产值维度。 |
| **FAOSTAT 真实数据**（见上） | 批量 CSV | 活牛存栏/屠宰/牛肉产量 | **最省事替占位方案**——直接拉真实序列替换 `paraguay_slaughter` 种子。 |
| **USDA FAS（巴拉圭牛报告）** | PDF | 出口/存栏展望 | 行较薄。 |

---

## 四、日本 —— 补充/替代源

| 源 | 类型 | 可补字段 | 备注 |
| --- | --- | --- | --- |
| **财务省 貿易統計（海关）** | CSV 下载 | 牛肉进出口（HS 0201/0202/0206）按伙伴国 | `customs.go.jp/toukei/index.htm`（CSV/Excel 下载）。补 e-Stat 贸易表的伙伴国粒度。置信度高。 |
| **e-Stat「食料需給表（Food Balance Sheet）」** | API | 牛肉国内供给/消费/自给率 | 表号需查（`食品供需表`）。补"消费/自给率"维度，主篇未列。 |
| **e-Stat「畜産物流通調査」** | API | **胴体重、枝肉生産量**（主篇已提，此处强调：这才是修 `carcass_weight_kg`/`production_kg` 塌陷的正解表） | 改 `japan_estat.py` 表清单即可，无需新接入。 |
| **農水省 統計データ JSON** | JSON | 各类畜牧统计 | MAFF 部分统计以 JSON 提供（经 e-Stat API）。 |
| **USDA FAS 東京 GAIN** | PDF | 产量/贸易展望 | 次级。 |

---

## 五、韩国 —— 补充/替代源（主篇已列 KOSIS/KAMIS/KAPE，此处补缺口）

| 源 | 类型 | 可补字段 | 备注 |
| --- | --- | --- | --- |
| **관세청（Customs Service）贸易统计** via `data.go.kr` | API/CSV | 牛肉进出口（HS 02）按月/伙伴 | 补 `korea_imports`（已有 Comtrade）的海关口径与时效。 |
| **MAFRA（農林畜産食品部）畜産統計** | CSV/报表 | 韩牛/肉牛存栏、出栏、饲料 | 与 KOSIS 同源但更细的畜牧专项；经 `data.go.kr` 或 `mafra.go.kr`。 |
| **aT（농수산물유통공사）** | API/CSV | 畜产品价格（含韩牛）、流通 | 与 KAMIS 互补（KAMIS 偏零售价，aT 偏批发/流通）。 |
| **KOSTAT / KOSIS**（主篇已列） | API | 存栏/出栏 | 已是主源。 |
| **USDA FAS 首尔 GAIN** | PDF | 产量/贸易展望 | 次级。 |

---

## 六、优先级建议（基于补充源）

1. **P0 — 接 FAOSTAT 真实批量数据**：一次性解决墨/巴 `slaughter` 占位问题（真实源替换种子），且覆盖全部 4 国的产量/存栏长序列。改动小、收益大。
2. **P0 — USDA FAS PSD**：补日/韩"产量/消费/库存"缺口，机构权威、免费。
3. **P1 — 日本扩 e-Stat 表**（食肉/流通/食料需給）+ 财务省贸易 CSV：修复胴体重/产量塌陷 + 补消费/自给率。
4. **P1 — 韩国补 MAFRA/KOSTAT 畜牧专项 + 海关贸易**：让 `korea_hanwoo` 从 0 行空表变真实（主篇 KOSIS/KAMIS/KAPE 已能填大部分，此补剩余维度）。
5. **P2 — INEGI / DGEEC 普查基线**：作存栏校准，非必须。

---

## 七、待办（联网核实清单，工具恢复后立即执行）

- [ ] USDA FAS PSD Online API 注册地址 + token 流程 + 牛胴体肉 commodity code
- [ ] FAOSTAT 当前批量下载 URL 是否免 key、CSV schema
- [ ] INEGI API 牛类指标 code + token 申请
- [ ] 日本财务省贸易统计 CSV 下载路径、e-Stat 食料需給表表号
- [ ] 韩国 MAFRA / 관세청 `data.go.kr` 数据集 ID 与 key 申请
- [ ] DGEEC Paraguay 是否提供机器可读 CSV

> 注：以上"置信度"均为模型对机构存在性与数据范畴的判断；**端点 URL、字段精度、是否需 key 一律以联网实测为准**。
