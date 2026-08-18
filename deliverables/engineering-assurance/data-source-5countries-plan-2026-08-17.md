# Global Cattle 5 国真实数据源接入方案

**日期**：2026-08-17 **工作流**：数据源治理（真实数据源接入，替代 seed 占位假数据） **背景**：`scripts/seed_new_collectors.py` 曾用 `random.Random(42)` 给 5 国灌入 96 行随机假数据（2018-2025），屠宰/存栏数据从未接入真实源。本方案推进真实接入。

---

## 📌 TL;DR（执行摘要）

- **日本已修复**：`japan_estat.py`（1536 行）早已完整实现 e-Stat API v3.0 真实数据（屠宰 1985→2024、存栏 1960→2025），只是 `japan_estat` collector 不在 `_SOURCE_META` 被 fetch-all 遗漏。已补进 `_SOURCE_META`（44=44 一致），实跑验证 e-Stat 活着（inserted=27）。
- **4 国侦查完成**：韩国 KOSIS（JSON API，可行）、墨西哥 SIAP（Excel 下载，可行）、巴拉圭 SENACSA（PDF/Excel，中低）、南非 SAMIC/DAFF（PDF 报告，低）。
- **可行性排序**：韩国 > 墨西哥 > 巴拉圭 > 南非。
- 严重度分布：🔴已解决 1（日本）/ 🟡进行中 4（韩/墨/巴/南）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                           |
| ---------- | ---------------------------------------------- |
| 日本       | ✅ 已修复（e-Stat 接线 + `>=2024` 跳过修复）   |
| 韩国       | 🟡 有 Open API，需免费 key + 找 tblId          |
| 墨西哥     | 🟡 有 Excel 下载（nube.siap.gob.mx），需找直链 |
| 巴拉圭     | 🟠 SENACSA PDF/Excel，需深挖下载页             |
| 南非       | 🟠 SAMIC/DAFF PDF 报告，自动化最难             |
| 建议下一步 | 先韩国（最可行），跑通模式后复制               |

---

## 🔍 4 国侦查结论（逐个官网侦察结果）

| 国家 | 官方机构 | 数据源 | 形式 | 自动化可行性 | 下一步 |
| --- | --- | --- | --- | --- | --- |
| 韩国 | 统计局（KOSIS） | `kosis.kr/openapi` `statisticsParameterData.do` | JSON API | 🟢 高 | 注册免费 API key + 定位韩牛屠宰/存栏 tblId |
| 墨西哥 | SIAP | `nube.siap.gob.mx/cierre_pecuario/`（畜牧业生产统计年鉴）+ `infosiap.siap.gob.mx/gobmx/datosAbiertos.php`（开放数据） | Excel/CSV | 🟡 中 | 定位屠宰量的具体 Excel 直链 |
| 巴拉圭 | SENACSA | 官网屠宰月报（世界牛肉报告引用的月度屠宰数据来源） | PDF/Excel | 🟠 中低 | 深挖 senacsa.gov.py 数据下载页 |
| 南非 | SAMIC + DAFF | `samic.co.za`（屠宰数据验证）+ DAFF 统计 | PDF 报告 | 🟠 低 | SAMIC 屠宰数据可能需订阅/联系，确认是否有公开 xlsx |

### 韩国 KOSIS Open API 关键参数（已摸清）

- 文档：`https://kosis.kr/openapi/index/index.jsp`（需注册免费 API key）
- 端点：`https://kosis.kr/openapi/Param/statisticsParameterData.do`
- 参数：`orgId`（机构，统计局=101）、`tblId`（表）、`itmId`、`objL1~objL8`、`prdSe`（周期 Y/M）、`startPrdDe`/`endPrdDe`、`format=json`
- 参考封装：CRAN `kosis` R 包（getStatData/getStatList/getStatMeta）

### 墨西哥 SIAP 关键入口（已摸清）

- 畜牧年鉴：`https://nube.siap.gob.mx/cierre_pecuario/`（含屠宰量 Excel/CSV）
- 开放数据：`http://infosiap.siap.gob.mx/gobmx/datosAbiertos.php`
- 参考已有适配器：`uruguay_adapter.py` 的 `_fetch_weekly_xlsx`（aiohttp 下载 + openpyxl 解析 + INSERT OR IGNORE 幂等）

---

## 🛠️ 已完成的修复（本任务内）

1. **japan_estat 接线**：`_base_repositories.py` 的 `_SOURCE_META` 补 `japan_estat`（API 类型，source_dir=japan），现在 44=44 与 `COLLECTOR_REGISTRY` 完全一致。
2. **5 国贸易 `>=2024` 硬编码跳过**：`japan_maff/korea_krei/mexico_senasica/paraguay_senacsa/south_africa_daff` 5 个 adapter 的 `if last_year >= 2024` → 动态当前年份，贸易数据恢复更新。
3. 代理确认：`backend/.env.local` 的 `PROXY_HTTP/PROXY_HTTPS = http://127.0.0.1:17891` 已配置（adapter 经 `_load_env()` 读取）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 韩国：注册/确认 KOSIS API key，定位韩牛屠宰（도축）与存栏（사육）tblId，实现 korea_krei.py 真实抓取 | 开发 | P1 | 本轮 |
| 2 | 墨西哥：定位 nube.siap.gob.mx 屠宰量 Excel 直链，实现 mexico_senasica.py 真实抓取 | 开发 | P1 | 本轮 |
| 3 | 巴拉圭：深挖 SENACSA 数据下载页，确认是否有稳定 xlsx 直链 | 开发 | P2 | 下轮 |
| 4 | 南非：确认 SAMIC 屠宰数据是否公开可下载，或改用 DAFF 统计 | 开发 | P2 | 下轮 |
| 5 | 清理 5 国 seed 假数据（96 行占位），改由真实源覆盖（删除前先备份） | 开发 | P2 | 接入后 |

---

## ⚠️ 待完善 / 已知局限

- KOSIS API key 需在 `kosis.kr/openapi` 注册（免费），key 值需写入 `backend/.env.local` 的 `KOSIS_API_KEY`。
- SIAP/SENACSA/DAFF 的 Excel/PDF 直链可能不稳定（政府网站改版），需定期校验。
- 4 国官方源均为韩语/西语/南非英语网站，字段映射需人工核对（日期列、分类列、单位）。
- 日本 e-Stat 屠宰数据最新到 2024-01（e-Stat 畜产统计年度发布滞后），存栏到 2025-01，属正常发布节奏。

---

## 📚 数据来源 & 产出索引

- 日本：`adapters/japan_estat.py`（e-Stat API v3.0，已实现）+ `japan_estat_collector.py`
- 韩国：KOSIS Open API 文档 + CRAN `kosis` R 包（getStatData 参数）
- 墨西哥：`nube.siap.gob.mx/cierre_pecuario/` + `infosiap.siap.gob.mx/gobmx/datosAbiertos.php`
- 巴拉圭：SENACSA 官网（世界牛肉报告引用的月度屠宰数据来源）
- 南非：`samic.co.za/services/slaughter-figures` + DAFF Statistics
- 占位证据：`scripts/seed_new_collectors.py`（`random.Random(42)` 灌假数据）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
