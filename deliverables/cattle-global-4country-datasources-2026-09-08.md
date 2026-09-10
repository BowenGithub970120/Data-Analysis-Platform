# 全球牛肉模块 · 四国可接入的官方牛类数据源（全网调研 2026-09-08）

> 目的：为之前审计发现的"无法更新字段"找真实替代源。范围：墨西哥 / 巴拉圭 / 日本 / 韩国，牛类（活牛存栏、屠宰、胴体重、产量、价格、贸易）。结论：4 国都有官方源；**韩国、日本已有标准开放接口**，墨西哥/巴拉圭需从官方统计门户解析（多为 Excel/PDF）。

---

## 🇰🇷 韩国（缺口最大，但可接入源最多、最标准）

当前：`korea` 源 = SKIPPED，`korea_hanwoo` 为 0 行空表，`korea_imports` 仅 Comtrade。→ 下列 3 个官方源可完整填补韩牛存栏/屠宰/价格系列。

### 1. KOSIS 开放 API（存栏/屠宰头数）✅ 最优先

- **机构**：Statistics Korea（통계청）/ KOSTAT
- **数据**：가축통계조사（家畜统计调查）—— 韩牛+肉牛存栏（按季度，全国+道市）、出栏、奶牛
- **接口**：`https://kosis.kr/openapi/Param/statisticsParameterData.do`（REST，JSON/XML）
- **鉴权**：免费 API key，官网 `https://kosis.kr/openapi/index/index.jsp` 申请
- **填补**：`korea_hanwoo` 的存栏/出栏头数（替代空表）
- **参考**：R 包 `kosis` 已封装（`orgId`/`tblId`/`prdSe` 参数）；2025 Q2 韩牛+肉牛存栏 340.5 万头（KOSTAT 公报）

### 2. KAMIS 农产品价格开放 API（韩牛价格）✅ 高优先

- **机构**：aT（韩国农水产食品流通公社）
- **数据**：每日批发/零售价；畜产类目 `p_itemcategorycode=500`；**`p_itemcode=514` = 한우(등심/韩牛)**、`515`=돼지(삼겹)；`01`=零售 `02`=批发
- **接口**：`http://www.kamis.or.kr/service/price/xml.do?action=periodProductList&p_cert_key={KEY}&p_cert_id={ID}&p_returntype=json&p_itemcode=514&p_startday=YYYY-MM-DD&p_endday=YYYY-MM-DD`
- **鉴权**：免费 cert_id + cert_key（`https://www.kamis.or.kr/customer/reference/openapi_list.do` 申请，约 1 工作日）
- **填补**：`korea_hanwoo` 的 `price` 系列（当前全空）—— 直接拿到韩牛日度/月度价格
- **第三方封装**：`kamis-cli`（npx 可用）、Spring-AI `getKamisAgriPrice` 工具已验证端点

### 3. KAPE「Dabom」畜牧供需信息（韩牛屠宰/出货/存栏）✅ 高优先

- **机构**：축산물품질평가원（Korea Animal Products Quality Evaluation Institute）
- **数据**：Livestock Supply and Demand Status —— 韩牛/肉牛/奶牛的**饲养头数、可繁母牛、出货头数、转移、死亡率**，按月、分地区，CSV/XLSX 下载
- **门户**：`https://www.ekapepia.com/v3/supplyTrend/...`（Dabom 站点）；公共数据门户 `data.go.kr` 文件编号 `15162532`
- **鉴权**：公开免费，CSV/XLSX 直接下载
- **填补**：`korea_hanwoo` 的屠宰/出货量 + 存栏（官方韩牛供需系列，正是我们缺失的核心）

> **韩国小结**：KOSIS（头数）+ KAMIS（价格）+ KAPE（韩牛供需）三源组合，可 100% 重建韩牛系列，且全为免费开放接口。难度低，建议优先做。

---

## 🇯🇵 日本（接口已接，但取错表 —— 缺胴体重/产量表）

当前：e-Stat API 已接入，但 `production_kg` / `carcass_weight_kg` / `price_jpy_per_head` 三字段 100% 空，production/slaughter 序列冻结 2024。→ 不是"没源"，是**当前 adapter 只抓了不含产量/胴体的表**；e-Stat 里有对应表可补。

### e-Stat API（统一入口，已用）

- **接口**：`https://api.e-stat.go.jp/rest/3.0/app/getStatsData`（需免费 appId，`e-stat.go.jp` 注册）
- **农业·畜产类目（`bunya_l=04`）下可用表**：
  - **畜産統計調査**（Livestock Statistics Survey）—— 牛存栏、出荷头数
  - **食肉検査等情報還元調査 / 食肉統計** —— **胴体重量、按畜种肉产量**（= 补 `carcass_weight_kg` / `production_kg` 的关键表）
  - **畜産物流通調査**（Livestock Distribution Survey）—— 胴体重、肉流通量
  - **牛乳乳製品統計** —— 奶牛相关
- **填补**：把 adapter 从"仅牛统计表"扩展到上述**食肉/流通表**，即可拿到胴体重与产量 → 修复生产图/胴体重图塌陷
- **注意**：e-Stat 部分表发布频率低（年/年度），2025 版可能未出 → 需在 adapter 里做"最新可用年"回退，而非报错
- **JMGA（日本肉类分级协会）**：有和牛胴体分级数据，但**非开放 API**（需商业授权），不建议纳入

> **日本小结**：无需新接源，改 `japan_estat.py` 的表清单即可。中难度（需定位正确的統計表ID + 字段映射）。

---

## 🇲🇽 墨西哥（替换 FAOSTAT 占位 = 官方 SIAP）

当前：`mexico_slaughter` 为 FAOSTAT 占位种子数据（非真实源）。→ 官方 **SIAP** 提供全国牛屠宰/存栏/产量/胴体重年度数据。

### 1. SIAP · SIACON NG（官方农业食品统计）✅ 推荐

- **机构**：SADER / Servicio de Información Agroalimentaria y Pesquera
- **数据**：
  - **Cierres anuales de la producción pecuaria**（畜牧生产年度结算）：存栏、屠宰头数、**每千克价格、胴体重量、产值**
  - Programas anuales de la producción pecuaria / Población ganadera nacional（存栏）
  - Avances mensuales de la producción pecuaria（月度进度）
- **门户**：`https://www.gob.mx/siap` · SIACON 数据库 `gob.mx/siap/documentos/siacon-ng-161430`
- **访问**：网页交互查询 + Excel/CSV 导出（SIACON NG）；第三方有 harmonized SIACON 2003–2024 数据集（figshare DOI `10.6084/m9.figshare.32065674`）
- **填补**：`mexico_slaughter` 的官方 head_count + carcass_weight + 存栏 + 产量（替代 FAOSTAT 占位）
- **难度**：中（无标准 REST API，需 SIACON 查询/导出或 HTML/Excel 解析）

### 2. SENASICA（活牛流动 / 出口 / 屠宰能力）

- **数据**：SINIIGA 个体标识追溯、跨省活牛调动（检疫站）、对美活牛出口（24 份公报）、TIF 屠宰厂产能
- **填补**：活牛贸易流、出口量（补充 Comtrade 之外的本土维度）
- **难度**：中高（多为 PDF 公报/专题页）

> **墨西哥小结**：真实源存在且权威，但偏"门户+导出"形态，集成需写解析器。优先做 SIAP SIACON（牛屠宰/存栏/胴体年数据）。

---

## 🇵🇾 巴拉圭（替换 FAOSTAT 占位 = 官方 SENACSA）

当前：`paraguay_slaughter` 为 FAOSTAT 占位种子数据。→ 官方 **SENACSA** 按月发布出口厂屠宰量（分公牛/阉牛/母牛/小母牛）+ 胴体重 + 肉吨数。

### 1. SENACSA · Faena（官方屠宰统计）✅ 推荐

- **机构**：Servicio Nacional de Calidad y Salud Animal（SENACSA）
- **数据**：每月**出口冷藏厂屠宰头数**（按类别：toros/bueyes/vacas/novillos/novillas）、**平均胴体重（kg）**、产肉吨数
  - 例：2025-05 屠宰 222,068 头，平均胴体 247.2 kg；2025 累计 978,681 头（World Beef Report 均引 SENACSA 官方）
- **门户**：SENACSA 官网 faena 公报（月度 PDF/报表）
- **填补**：`paraguay_slaughter` 的官方 head_count + **carcass_weight_kg**（直接补胴体重，比墨西哥更易拿）
- **难度**：中（月度公报解析；World Beef Report / Tridge 已验证数据可得性）

### 2. MAG · datos.gov.py（存栏普查）

- **数据**：Censo Agropecuario Nacional 2022（全国农业普查，含牛存栏按牧场规模）—— `https://www.datos.gov.py/dataset/censo-agropecuario-nacional-can-2022`
- **填补**：牛存栏基线（低频，普查级）
- **难度**：低（开放 CSV/数据门户）

### 3. FAOSTAT bulk（HDX，已用占位）

- `data.humdata.org/dataset/pry-faostat-crops-livestock-production` —— 可作为兜底，但仍是 FAO 估算，非本国官方

> **巴拉圭小结**：SENACSA faena 是最直接的真实替代（含胴体重），建议优先解析其月度公报。

---

## 对接优先级建议

| 优先级 | 国家 | 源 | 类型 | 填补字段 | 难度 |
| --- | --- | --- | --- | --- | --- |
| P0 | 🇰🇷 韩国 | KOSIS + KAMIS + KAPE/Dabom | 开放 API/CSV | 韩牛存栏/屠宰/价格（空表重建） | 低 |
| P0 | 🇯🇵 日本 | e-Stat 食肉/流通表 | 已有 API，扩表 | 胴体重/产量（塌陷修复） | 中 |
| P1 | 🇵🇾 巴拉圭 | SENACSA faena | 官网公报解析 | 官方屠宰+胴体重（替占位） | 中 |
| P1 | 🇲🇽 墨西哥 | SIAP SIACON NG | 门户/Excel 解析 | 官方屠宰/存栏/胴体（替占位） | 中 |

**一句话**：韩日两国有现成开放接口，接上即可消除最大两块空白；墨巴需从官方统计门户做解析器替换 FAOSTAT 占位。所有源均免费。

---

_调研方法：WebSearch 多组（官方门户 + API 文档 + 第三方封装验证），覆盖西/英/日/韩多语。未做端点实拉取，落地前需对每个源做一次连通性+字段 schema 验证。_
