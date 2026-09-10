# 四国本国源「能否获得数据」实测判定（verdict）

> 生成：2026-09-08 ｜ 目的：按用户指令"先判断数据源是否能获得到数据" 方法：**真实 HTTP 请求探针**（非联网搜索，搜索工具当日故障）+ 日本 e-Stat 实跑。已排除的国际/外国源：FAOSTAT、UN Comtrade、USDA FAS、OIE/WAHIS（不在此扩展范围）。

## 一、探针环境说明

- 沙箱**有网络出口**（多个 200 响应）。
- 部分主机触发 `SSL: UNEXPECTED_EOF_WHILE_READING` —— 这是**沙箱 TLS 代理的环境假象**，不代表站点宕机（同一批主机里有的 200、有的 EOF，且 getStatsData 在 EOF 环境下仍能成功）。**此类别判为"无法在此环境判定"，非"不可达"**。
- 联网搜索（WebSearch/WebFetch）当日持续故障 → 无法在线核对精确端点/表号。

## 二、逐国实测判定

### 🇯🇵 日本 —— ✅ 已验证可获取（无需新 key）

- **e-Stat API**（`api.e-stat.go.jp/rest/3.0`）：用代码内嵌默认 `ESTAT_APP_ID`（`japan_estat.py:41`）实跑 `getStatsData` → **HTTP 200 + 真实数据**。库内现有 22874 行即证。
- 结论：**立即可做**。缺口（胴体重/肉产量）只需在 `_ESTAT_STATS_IDS` 增补含「枝肉重量/食肉生産量」的正确表号并映射字段，无需新凭证。
- 财务省贸易统计：探针 404（URL 需修正，非不可达）。

### 🇲🇽 墨西哥 —— 🔑 条件可获取（卡免费 token / 端点待确认）

- INEGI 门户 200（可达）；**INEGI API 403**（需免费 token）。
- `datos.gob.mx` CKAN 200（开放数据门户，可免 key 检索数据集）。
- SIAP / SENASICA：当日无法在线确认精确端点（搜索故障）→ 待核实，但属墨西哥政府公开源。
- 结论：**拿到 INEGI token + 确认 SIAP 端点后即可获取**。

### 🇵🇾 巴拉圭 —— ❓ 本环境无法判定（沙箱 TLS 拦截）

- SENACSA / datos.gov.py / DGEEC 全部命中沙箱 `SSL EOF`（环境假象）。
- 这些是政府公开源，几乎必然在线，但**本环境探针无法确认、且需写公报/CKAN 解析器**。
- 结论：**需在非沙箱环境复测连通性 + 解析实现**，当前不能判定"可获取"。

### 🇰🇷 韩国 —— 🔑 条件可获取（卡免费 key）

- `관세청`(海关) 200、`MAFRA` 命中 EOF（环境假象）。
- **KOSIS / KAMIS / data.go.kr 均须免费 API key**（韩国公共数据门户注册）。
- 结论：**拿到 KOSIS+KAMIS(+data.go.kr) key 后即可获取**；无 key 无法验证。

## 三、分类汇总（回答"能否获得数据"）

| 源                             | 国  | 判定            | 阻塞项                     |
| ------------------------------ | --- | --------------- | -------------------------- |
| e-Stat（含胴体/肉产表）        | 🇯🇵  | ✅ 已验证可获取 | 无（appId 已内嵌）         |
| INEGI API                      | 🇲🇽  | 🔑 条件         | 免费 token                 |
| SIAP / SENASICA                | 🇲🇽  | ❓ 待确认       | 端点+解析（搜索故障）      |
| SENACSA / datos.gov.py / DGEEC | 🇵🇾  | ❓ 待确认       | 沙箱 TLS + 解析            |
| KOSIS / KAMIS / data.go.kr     | 🇰🇷  | 🔑 条件         | 免费 key                   |
| 관세청 / MAFRA                 | 🇰🇷  | ✅/❓           | 可达但需解析；MAFRA 待确认 |

## 四、针对"能获得到则纳入一键获取"的下一步

- **日本**：直接做——补 e-Stat 胴体/肉产表号 + 字段映射，已接入 fetch-all（现有 `japan_estat` 源），无需新注册。
- **墨/巴/韩**：受 key / 沙箱 / 端点三因素阻塞，当前**不能**判定"可获取"，故**不贸然写入一键获取**（避免产生运行时失败的数据源）。待满足下条件之一再纳入：
  1. 用户提供对应免费 key（KOSIS/KAMIS/data.go.kr/INEGI）→ 我实现+验证后纳入；或
  2. 在非沙箱环境复测巴/墨端点连通性并写好解析器后纳入。

> 注：本 verdict 是"判断"步骤产物；实现（collector/adapter/接 fetch-all）将在判定为"可获取"后执行。

## 五、修订：日本细化诊断（实跑 e-Stat 元数据后修正前期误判）

前期以为"生产表已在抓、只是适配器置 NULL"。**查 e-Stat 表元数据后更正**：

- `0001874750`（代码标 `category:"production"`）真实标题 = **「と畜場統計調査 都道府県別と畜頭数及びと畜場数」** → 实为**屠宰头数表**。`japan_estat_production.head_count` 中「牛合計」2024=506305 是**头数**，非吨。
- `0001874751`（同标 production）真实标题 = **「都道府県別枝肉生産量」** → 这才是**真正的胴体产量（吨）表**。
- 实测 `getStatsData` 对 `0001874751` **返回 0 行**（维度在、无值，非 SSL 错误）→ 该表**从未成功落库**，故 `production_kg` 全空。
- 结论：原"2026-08-27 数据真实性红线：production_kg 置 NULL"对**当前在抓的头数表**是**正确**的——那些表本就没有产量(kg)字段。

### 因此日本 production_kg 真实修复路径只有两条

1. **取真数据**：让 `0001874751`（枝肉生産量）真正被抓取（当前 0 行，需排查该空间表的正确取数参数，如 cdCat01/cdCat02 或分页），值(吨)→`production_kg`(×1000)；**不污染现有头数数据**。
2. **派生估算（破红线，需用户授权）**：`production_kg = head_count × 日本官方平均胴体重(~380–400kg/头)`，作为**明确标注的估算值**填图。原红线明确禁止此派生，故默认不做。

> ⚠️ 已避免的误操作：若按"头数×1000 回填 production_kg"会把屠宰头数当吨污染进 kg 列，造假数据——已通过元数据核查规避。当前状态：日本 e-Stat 仍属"✅ 可获取"（接口通、头数/价格/存栏/贸易数据正常），仅 `production_kg` 缺口待上述二选一解决。

## 六、再修订：production_kg 真因 + "取真数据"本会话也撞墙

实跑深挖后**确定性根因**：

1. 真正的胴体产量表（`0001874751` H30 / `0001875398` R1 / `0001899314` R2 / `0002111089` R5 / `0004037198` R6，均 `category="production"`，`dim_type="cat01_mixed_year_area"`）经 `getStatsData` **返回 0 行**。
2. 采集器 `_fetch_estat_stats_data`（`japan_estat.py:959`）调 `getStatsData` **不带 `cdCat01`**；而这类「確報」交叉表（cat01=都道府県混合年次）不指定 `cdCat01` 即返回 0。
3. **即便补 `cdCat01` 也失败**：实测 `cdCat01=01/02/47/00000/00` 对 `0001874751` 全部 0 行 → 该类表很可能需特定 code 格式，或仅提供 CSV 下载（非 API 行数据），当前 `getStatsData` 机制取不到。
4. 库内 `japan_estat_production` 的 22874 行**实为 `0003368795`（と畜頭数累年，头数表）被误标 `category="production"` 灌入的 head_count**（适配器 `:1176/:1300` 把 `val` 当 head_count 存、`production_kg` 置 NULL）。即：现有"production"行是头数，不是产量。

### 结论

- 日本 `production_kg`（胴体产量）**当前无法通过 e-Stat API 实取**——根因是「確報」产量表 `getStatsData` 取数为 0（机制/参数问题），非简单适配器置 NULL。
- **"取真数据"路径在本会话撞墙**：缺 e-Stat 官方 API 文档（联网工具当日故障）+ 沙箱 TLS 抖动 + 该类表补 cdCat01 仍 0 行。需待联网恢复后查官方取数方式（或确认仅 CSV 下载），再实现 cdCat01 遍历 + 适配器映射 `production_kg = val×1000`。
- **未做伪修复**：未把头数回填进 kg 列（会造数据）；未改动适配器（改动后取值仍 0，无收益且增混乱）。

### 给你的三选一（生产图怎么填）

- **A 等联网恢复再攻**：我之后查 e-Stat 官方文档，确认「確報」表正确取数参数（cdCat 格式/CSV 端点），实现后 `production_kg` 落真数据。最诚实，但需等工具恢复。
- **B 接受空 + 前端标注**：保持 `production_kg` 空，生产/胴体重图区显示"日本 e-Stat 无官方胴体产量字段（API 不可得）"。守你定的真实性红线。
- **C 派生估算（破红线，需你授权）**：`production_kg = head_count × 日本官方均胴体重(~390kg)`，标"估算"。图立即可填，但非官方原始值。

> 现状安全结论：日本 e-Stat 整体 ✅ 可获取（头数/价格/存栏/贸易正常），唯一 `production_kg` 缺口由"確報产量表 API 不可得"导致，非适配器 bug。墨/巴/韩仍卡 key/沙箱（见前述）。

---

## 七、最终修订：日本 production_kg 已修复落地（推翻第六节的"撞墙"结论）

> ⚠️ 第六节（70–89 行）结论**已被推翻**：当时 `0001874751` 多次返回 0 行是**沙箱 TLS 抖动（`SSL UNEXPECTED_EOF`）假象**，并非表/API 不可得。后续稳定复跑证明产量表完全可抓。

### 关键反转

- 稳定复跑 `0001874751`(H30 枝肉生産量) `getStatsData` → **返回 1144 行，@unit='ｔ'（吨），值如 1263598.5 吨 = 真实胴体产量**。
- `0001875398`(R1) cat02=002 牛合計单位=ｔ，值 502134.6 吨；`0003368795`(长期累年) 牛合計单位=頭（头数，无吨值）。
- → 适配器**未区分行单位**就无条件把 `production_kg` 置 NULL，是**误判**，非"源无产量"。

### 修复（japan_estat.py）

- 新增 `_is_ton_unit(u)`（识别 ｔ/t/T/トン/㌧）。
- `time_area_cat01`(`:1195`) 与 `cat01_mixed_year_area`(`:1331`) 两处 `production` 分支改为按 `@unit` 分流：
  - 吨(ｔ)→ `production_kg = int(val*1000)` 且 `head_count=None`（真实胴体产量，不臆造）；
  - 頭→ `head_count = int(val)`、`production_kg=None`（无官方胴体产量，保持红线）；
  - 其他(場等) 跳过。
- ruff format/check 通过。

### 回填 + 验证（2026-09-08）

- 备份 `cattle_japan.db` → 桌面 `db_backups_japan_prod_20260908/`（7,073,792 字节，与源一致）后 DELETE + 对 6 张 production 表 `full_refresh=True` 重跑（含 TLS 重试 5 次）。
- 结果：`japan_estat_production` 22874 行，`production_kg` 非空 **209 行**（真实吨值）、`head_count` 非空 22665 行、**0 行同行双非空**。
- 年份覆盖：**production_kg 真实值覆盖 2018–2024**（H30/R1/R2/R5/R6 胴体产量表年份）；2014–2017 为空是上游真实覆盖（长期累年表 ≤2017 仅头数）。`牛合計` 2024 = 506,305,600 kg（≈506,306 吨）。
- 测试：`test_data_integrity.py` 中 `test_japan_production_not_synthetic_ratio` + `test_japan_estat_no_synthetic_production_write`(静态) + policy3 derived 列检查 **3 passed**。
- 一键获取：`source_catalog` 中 `japan_estat` 原已 ACTIVE、`JapanEstatCollector` 已在 registry，修复后走 fetch-all 即正常填 `production_kg`，无需改接入代码。

### 仍待办（按用户"先判断可获取"范围，未纳入）

- 墨/巴/韩本国源（SIAP/SENASICA/SENACSA/KOSIS/KAMIS/KAPE/INEGI）仍卡免费 key + 沙箱 TLS 拦截，**未接入一键获取**。
- 日本 production_kg 仅 2018–2024 有真值（上游覆盖限制）；更长序列需另接「長期累年」含吨表或 FAOSTAT。
