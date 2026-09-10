# 四国（墨/巴/日/韩）牛类「可补数据源 × 字段 × 频率」逐国清单

> 生成：2026-09-08 ｜ 目的：回答"除已接入的，分别还有哪些源、能补哪些字段、什么频率" ⚠️ 联网工具（WebSearch/WebFetch）本轮仍故障，端点 URL / 是否需 key / 字段精度均标「需联网核实」。「现状」来自前序端到端审计（已读代码 + 实库验证）；「可补源」来自知识库。

---

## 🇲🇽 墨西哥（现状库 `cattle_mexico.db`）

### 现状（已接入）

| 表 | 源 | 字段 | 频率 | 状态 |
| --- | --- | --- | --- | --- |
| `mexico_exports` | UN Comtrade 投影 | 出口量/额（HS 02 牛肉） | 月度 | ✅ 真实可更新 |
| `mexico_slaughter` | FAOSTAT **占位种子** | head_count, carcass_weight_kg | — | ⚠️ 非真实源，重跑不变 |

### 可补数据源 / 字段 / 频率

| 补充源 | 能补的字段（缺口） | 频率 | 难度 |
| --- | --- | --- | --- |
| **SIAP · SIACON NG**（`gob.mx/siap`） | 真实屠宰头数+胴体重+肉吨数、存栏(existencias)、产值 → 替 `mexico_slaughter` 占位 | 月度（屠宰）/ 年度结(cierre pecuario) | 中（网页导出→解析） |
| **SENASICA**（`gob.mx/senasica`） | 活牛流动许可、出口卫生证书、动物卫生 | 持续/周期 | 中 |
| **INEGI** 开放 API（`inegi.org.mx`） | 存栏普查基线、畜牧产值 | 5 年一次普查 + 年度经济普查 | 低（API 标准） |
| **USDA FAS PSD** | 牛胴体肉产量、消费、库存 | 年度 | 低 |
| **FAOSTAT 真实批量** | 活牛存栏/屠宰、牛肉产量（替占位） | 年度 | 低（免 key 下载） |

---

## 🇵🇾 巴拉圭（现状库 `cattle_paraguay.db`）

### 现状（已接入）

| 表 | 源 | 字段 | 频率 | 状态 |
| --- | --- | --- | --- | --- |
| `paraguay_exports` | UN Comtrade 投影 | 出口量/额 | 月度 | ✅ 真实可更新 |
| `paraguay_slaughter` | FAOSTAT **占位种子** | head_count, carcass_weight_kg | — | ⚠️ 非真实源 |

### 可补数据源 / 字段 / 频率

| 补充源 | 能补的字段（缺口） | 频率 | 难度 |
| --- | --- | --- | --- |
| **SENACSA faena**（`senacsa.gov.py` 月度公报） | 分品种屠宰（公牛/阉牛/母牛/小母牛）+ **平均胴体重** + 肉吨数 → 替占位，且直接含胴体重 | **月度** | 低-中（公报 PDF/表→解析） |
| **MAG · datos.gov.py** 2022 农业普查 | 存栏基线（牛总头数/分区） | 普查（2022 最新） | 低 |
| **DGEEC/INE** 农业调查 | 存栏、农户数、畜牧产值 | 周期（年/隔年） | 中 |
| **USDA FAS PSD** | 牛胴体肉产量/出口 | 年度 | 低 |
| **FAOSTAT 真实批量** | 活牛存栏/屠宰/牛肉产量（替占位） | 年度 | 低 |

> 注：巴拉圭真实源偏"门户+月度公报"，但 SENACSA 直接给胴体重，比墨西哥更易拿。

---

## 🇯🇵 日本（现状库 `cattle_japan_estat.db` 主；`cattle_japan.db` 旧 MAFF）

### 现状（已接入，e-Stat/MAFF）

| 表 | 字段 | 频率 | 状态 |
| --- | --- | --- | --- |
| `japan_estat_inventory` | 存栏 | 年度→2025-01 | ✅ |
| `japan_estat_trade` | 进出口 | 月度→2025-01 | ✅ |
| `japan_estat_price` | price_jpy_per_kg | 月度→2024-12 | ✅（但 price_jpy_per_head 永久 NULL） |
| `japan_estat_slaughter` | head_count | 月度→2024-01 | ⚠️ carcass_weight_kg 永久 NULL |
| `japan_estat_production` | （production_kg 永久 NULL） | →2024-01 | ❌ 全空，前端生产/胴体重图塌陷 |

### 可补数据源 / 字段 / 频率

| 补充源 | 能补的字段（缺口） | 频率 | 难度 |
| --- | --- | --- | --- |
| **e-Stat「食肉統計 / 食肉検査等情報還元調査 / 畜産物流通調査」**（改 `japan_estat.py` 表清单即可） | **carcass_weight_kg、production_kg（肉产量）** → 修塌陷 | 年度（食肉統計按都道府県）/ 周期 | 低（接口已通，只换表） |
| **e-Stat「食料需給表」** | 国内供给、消费、自给率 | 年度 | 低 |
| **財務省 貿易統計**（海关 CSV） | 牛肉进出口（HS 0201/0202/0206）按伙伴国粒度 | **月度** | 低（CSV 下载） |
| **USDA FAS PSD** | 牛胴体肉产量、消费、库存 | 年度 | 低 |
| **FAOSTAT** | 长序列交叉校验 | 年度 | 低 |

> 注：日本最大缺口（胴体重/产量）其实**不用接新源**——e-Stat 里就有对应表，当前 adapter 只是没抓对表。

---

## 🇰🇷 韩国（现状库 `cattle_korea.db`）

### 现状（已接入）

| 表              | 源               | 字段      | 频率 | 状态                |
| --------------- | ---------------- | --------- | ---- | ------------------- |
| `korea_imports` | UN Comtrade 投影 | 进口量/额 | 月度 | ✅ 真实可更新       |
| `korea_hanwoo`  | （源 SKIPPED）   | —         | —    | ❌ 0 行空表，永不补 |

### 可补数据源 / 字段 / 频率（重建 `korea_hanwoo`）

| 补充源 | 能补的字段（缺口） | 频率 | 难度 |
| --- | --- | --- | --- |
| **KOSIS** 开放 API（`kosis.kr/openapi`，免费 key） | 가축통계조사：韩牛/韩牛×乳牛/肉牛 **存栏、出栏** | **季度**（3/6/9/12 月）+ 年度 | 低（标准 API） |
| **KAMIS** 开放 API（`kamis.or.kr`，免费 cert） | 한우(p_itemcode=514) **批发/零售价格** | **日度**（API 支持日/周/月聚合） | 低 |
| **KAPE「Dabom」**（`ekapepia.com` / `data.go.kr`） | 韩牛 **屠宰头数、出货、可繁母牛、批发价** | **月度** | 低（CSV/XLSX 公开） |
| **MAFRA 畜産統計** | 畜牧生产专项（存栏/出栏/饲料） | 月度/年度 | 低 |
| **관세청 Customs**（`data.go.kr`） | 牛肉进出口（HS 02）按月/伙伴 | **月度** | 低 |
| **USDA FAS PSD** | 牛胴体肉产量、消费 | 年度 | 低 |

> 注：韩国三主源（KOSIS+KAMIS+KAPE）组合可 100% 重建空表 `korea_hanwoo`，且**全免费、全有 API/CSV**，难度最低，建议优先。

---

## 汇总：频率维度一览

| 频率 | 可补源举例 | 对应字段 |
| --- | --- | --- |
| **日度** | KAMIS（韩牛价格） | 价格 |
| **月度** | SENACSA faena（屠宰）、財務省貿易統計、관세청、KAPE（韩牛屠宰/价格）、Comtrade（已有） | 屠宰、贸易、价格 |
| **季度** | KOSIS 가축통계조사 | 存栏、出栏 |
| **年度** | SIAP cierre、e-Stat 食肉/食料需給、USDA FAS PSD、FAOSTAT、INEGI 年度、DGEEC | 产量、消费、库存、存栏 |
| **普查（5~10 年）** | INEGI（5 年）、MAG 2022、DGEEC | 存栏基线、产值 |

## 优先级（按"补缺价值 / 接入难度"）

1. **P0 韩国**：KOSIS+KAMIS+KAPE 三源 → 直接消灭 0 行空表 + 全字段（日/月/季覆盖）。
2. **P0 日本**：改 e-Stat 表清单（食肉/流通調査）→ 修胴体重/产量塌陷；财务省 CSV 补伙伴粒度贸易。
3. **P1 墨/巴**：FAOSTAT 真实批量直接替占位（最省事）；再接 SENACSA/SIAP 拿月度真实屠宰+胴体重。
4. **P2 跨国**：USDA FAS PSD 统一补 4 国产量/消费/库存。

---

### 待联网核实清单（工具恢复后立即执行）

- [ ] SIAP SIACON NG 数据导出接口/CSV 路径、月度 vs 年度口径
- [ ] SENACSA faena 公报 URL 与结构（PDF→表解析可行性）
- [ ] e-Stat 食肉統計 / 畜産物流通調査 表号（statistical table id）
- [ ] KOSIS/KAMIS/KAPE `data.go.kr` 数据集 ID 与 key 申请流程
- [ ] USDA FAS PSD API 注册/endpoint、牛胴体肉 commodity code
- [ ] FAOSTAT 当前批量下载是否免 key、CSV schema
