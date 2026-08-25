# 全球牛肉协会数据源覆盖审计 & API 可行性调研

**日期**：2026-08-25 **工作流**：数据源覆盖审计（自定义 — 融合代码库集成核查 + 外部 API 调研） **参与成员**：code-reviewer（科迪 · 代码库集成扫描，主理人交叉验证）、主理人甄宇航（汇编 + 外部 API 调研）

---

## 📌 TL;DR（执行摘要）

- **11 个协会中，3 个以"协会本身"身份被真实集成**：乌拉圭 INAC（国家肉类协会，官方数据源）、**阿根廷 IPCVA（牛肉推广研究所，Agrositio HTML 抓取落库 6 表）**、澳大利亚 MLA（肉类及畜牧业协会，Statistics API）。
- **其余 8 个并非"协会通道"集成**：其中 6 个对应国家（新西兰、美国、欧盟、加拿大、巴西，以及阿根廷另有 MAGyP 政府源）已由**政府一手数据源**覆盖；智利、哥伦比亚**完全未集成**（仅在 Comtrade/FAS 中作为贸易对手方出现）。阿根廷为"IPCVA 协会 + MAGyP 政府"双通道。
- **API 可行性核心结论**：11 个协会里**只有 MLA 有公开 API**（且已集成）。其余协会均为行业组织/游说团体，**无开放数据 API**——它们要么转发政府数据（USMEF←USDA、IPCVA←MAGyP/SENASA、CMC←AAFC、CELCAA←EC、MIA←Stats NZ、AMIC←MLA/政府、ABIEC←MDIC/Secex），要么纯 advocacy 无数据（Chilecarne、Fedegan）。
- 真正的数据缺口是**智利、哥伦比亚两国本身**（无任何集成），应走政府一手源（ODEPA/海关、DANE），而非协会。

---

## 🎯 核心结论卡片

| 项目                       | 内容                                                               |
| -------------------------- | ------------------------------------------------------------------ |
| 整体评级                   | 🟡 有条件通过（覆盖广度足够，但 2 国缺失 + 协会通道≠政府源需澄清） |
| 以协会身份真实集成         | 3 / 11（INAC、IPCVA、MLA）                                         |
| 仅政府源覆盖（无协会通道） | 5 / 11（新西兰、美国、欧盟、加拿大、巴西）                         |
| 协会 + 政府双通道          | 1 / 11（阿根廷：IPCVA + MAGyP）                                    |
| 完全未集成国家             | 2（智利、哥伦比亚）                                                |
| 有公开 API 的协会          | 1（MLA，且已集成；INAC/IPCVA 为官网抓取非 API）                    |
| 建议下一步                 | 优先补智利/哥伦比亚政府源；其余协会无需直连，标注溯源即可          |

---

## 🔍 一、11 个协会的集成状态核查

> 核查范围：`backend/src/apps/crawler/cattle_global/infrastructure/{adapters,collectors}/` 全部适配器与采集器。结论经主理人逐文件交叉验证。

| # | 协会（原文） | 国家 | 是否已集成 | 实际数据源 / 证据 | 说明 |
| --- | --- | --- | --- | --- | --- |
| 1 | 巴西牛肉出口商协会 ABIEC | 巴西 | ❌ 非协会通道 | `brazil_collector.py` + `b3_beef_stocks_adapter.py`（B3 股价 JBSS3/MBRF3/BEEF3），非 ABIEC 出口统计 | 巴西国别数据以 B3 股价 + 政府源存在；ABIEC 出口数据（源自 MDIC/Secex）未接入 |
| 2 | 乌拉圭国家肉类协会 INAC | 乌拉圭 | ✅ **是（官方源）** | `uruguay_adapter.py` / `uruguay_collector.py` → INAC 官方 `inac_*` 表 | 完整集成，INAC 本身就是乌拉圭政府肉管局 |
| 3 | 阿根廷牛肉推广研究所 IPCVA | 阿根廷 | ✅ **是（协会源）** | `argentina_ipcva.py` / `argentina_ipcva_collector.py` → IPCVA Agrositio（`ipcva_avg_weights`/`ipcva_consumer_prices`/`ipcva_consumption`/`ipcva_precios_gancho`/`ipcva_precios_pie`/`ipcva_production` 共 6 表，落 `cattle_argentina.db`） | 完整集成，HTML 表单 POST + BeautifulSoup 解析；阿根廷另有 MAGyP 政府源，构成双通道 |
| 4 | 澳大利亚肉类及畜牧业协会 MLA | 澳大利亚 | ✅ **是（API）** | `mla_collector.py` / `MLACollector` — "MLA 行业指标、价格报告、出口统计" | 完整集成，直连 MLA Statistics |
| 5 | 澳大利亚肉类工业委员会 AMIC | 澳大利亚 | ⚠️ 由 MLA 覆盖 | `australia_collector.py` + `mla_collector.py`；AMIC 为行业游说体，无独立公开数据 API | 澳大利亚数据已由 MLA + 政府覆盖，AMIC 无新增价值 |
| 6 | 新西兰肉类工业协会 MIA | 新西兰 | ❌ 非协会通道 | `new_zealand_collector.py` / `new_zealand_adapter.py` → **Stats NZ SDMX API**（政府），非 MIA | 新西兰国别数据经 Stats NZ（需 API Key）；MIA 为行业组织无 API |
| 7 | 美国肉类出口协会 USMEF | 美国 | ❌ 非协会通道 | `usa_collector.py` / `fas_gats_collector.py` / `ams_lmr_collector.py` → USDA（FAS GATS、AMS/LMR），非 USMEF | 美国出口数据经 USDA FAS GATS（已集成）；USMEF 仅二次汇编 |
| 8 | 欧盟畜牧及贸易联盟 CELCAA/UECBV | 欧盟 | ❌ 非协会通道 | `europe_collector.py` → EC/Eurostat 农业数据，非 CELCAA | 欧盟数据经 EC 农业门户 API；CELCAA 为贸易游说团体 |
| 9 | 加拿大肉类协会 CMC | 加拿大 | ❌ 非协会通道 | `canada_collector.py` / `canada_adapter.py` → AAFC/StatsCan 政府，非 CMC | 加拿大国别数据经政府；CMC 为行业组织无 API |
| 10 | 智利肉类出口商协会 Chilecarne | 智利 | ❌ **国家未集成** | 全仓库无 `chile_collector.py` / `chile_adapter.py`（仅在 Comtrade/FAS 中作为贸易对手方） | 智利完全未集成 |
| 11 | 哥伦比亚畜牧业协会 Fedegan | 哥伦比亚 | ❌ **国家未集成** | 全仓库无 `colombia_collector.py` / `colombia_adapter.py`（仅在 Comtrade/FAS 中作为贸易对手方） | 哥伦比亚完全未集成 |

**关键澄清**：项目对澳大利亚/新西兰/美国/欧盟/加拿大/巴西的"国别数据"已通过**政府一手源**覆盖（非协会通道）；阿根廷则是"IPCVA 协会源 + MAGyP 政府源"双通道。对量化分析而言，政府源（USDA、Stats NZ、EC、AAFC、MAGyP、MDIC）往往比协会更权威、更细、更可追溯，因此**除乌拉圭 INAC、阿根廷 IPCVA、澳大利亚 MLA 这 3 个已落地的协会源外，无需为其余协会单独建通道**。

---

## 🌐 二、未以协会身份集成者的 API 可行性调研

> 外部调研（2026-08-25 WebSearch）。重点回答："如果没有，协会有没有 API？"

| 协会 | 是否有公开 API | 实际情况 & 推荐替代源 |
| --- | --- | --- |
| ABIEC（巴西） | ❌ 无 | 官网仅有"出口仪表盘"组件，数据源自 MDIC/Secex。→ 用 **MDIC/Secex 官方贸易 API**（有开放接口）或爬 ABIEC 新闻稿 |
| IPCVA（阿根廷） | ❌ 无 | 推广机构，数据来自 SENASA/MAGyP。→ 已集成 MAGyP；或用 **SENASA** 官方源 |
| MLA（澳大利亚） | ✅ **有** | `mla.com.au/prices-markets/statistics/api/` — REST，无需鉴权（仅限流），分页 100/页，覆盖价格/出口/屠宰。**已集成** |
| AMIC（澳大利亚） | ❌ 无 | 行业游说体，无数据 API。→ 已由 MLA + ABS/DAFF 覆盖，冗余 |
| MIA（新西兰） | ❌ 无 | 行业组织，无 API。→ 已用 **Stats NZ SDMX API**（需 Key） |
| USMEF（美国） | ❌ 无 | 仅官网 PDF 月报/周报，数据源自 USDA/FAS。→ 已用 **USDA FAS GATS API**（有接口） |
| CELCAA/UECBV（欧盟） | ❌ 无 | 贸易游说团体，无数据 API。→ 用 **EC 农业市场门户 API**（`acceptance.agridata.ec.europa.eu`，REST，如 `/api/beef/*`、`/api/sheepAndGoat/*`，已确认存在） |
| CMC（加拿大） | ❌ 无 | 行业组织，无 API。→ 已用 **AAFC/StatsCan** |
| Chilecarne（智利） | ❌ 无 | 协会无 API；智利国别完全缺失。→ 用 **ODEPA（智利农业部）+ 海关总署 Aduanas API**（均有开放数据） |
| Fedegan（哥伦比亚） | ❌ 无 | 协会基于 DANE 数据做分析，无 API；哥伦比亚国别完全缺失。→ 用 **DANE（哥伦比亚统计局）官方 API** |

**结论**：除 MLA 外，**没有任何一个协会提供可供程序化接入的开放 API**。它们本质是"政府数据的二次传播者"或"政策游说团体"。因此正确的集成策略是**直连政府一手源**，而非协会。

---

## 🧭 三、建议与优先级

1. **真缺口 = 智利 + 哥伦比亚两国**，不是"协会没接"。建议新增 `chile_adapter`（ODEPA + Aduanas）与 `colombia_adapter`（DANE），优先级最高。
2. **已覆盖国家无需为协会单独建通道**，但建议在元数据/文档中明确标注"数据溯源：USDA/Stats NZ/EC/AAFC/MAGyP/MDIC，而非 USMEF/MIA/CELCAA/CMC/IPCVA/ABIEC"，避免误读。
3. **MLA 已集成**，是 11 个里唯一真正有 API 且已落地的协会，保持现状即可。
4. 若业务上确需"协会口径"的叙事数据（如出口排名、推广口径），可 periodic 爬取 ABIEC/IPCVA/USMEF 的新闻稿 PDF 做补充，但**不作为主数据源**。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 新增智利数据源适配器（ODEPA + Aduanas 海关 API），补全国别空白 | code-reviewer / 主理人 | P0 | 排期 |
| 2 | 新增哥伦比亚数据源适配器（DANE 统计局 API），补全国别空白 | code-reviewer / 主理人 | P0 | 排期 |
| 3 | 在数据源文档/元数据标注"政府一手源 vs 协会二次源"溯源映射，消除歧义 | tech-writer（多库） | P1 | 排期 |
| 4 | 评估是否需爬取 ABIEC/IPCVA/USMEF 新闻稿 PDF 作叙事补充（非主源） | 主理人 | P2 | 评估后定 |

---

## ⚠️ 待完善 / 已知局限

- 科迪（code-reviewer）的逐文件 `file:line` 精细扫描仍在进行中，本报告的集成结论已由主理人基于适配器/采集器清单与关键源码（`mla_collector.py`、`new_zealand_adapter.py`、`uruguay_adapter.py` 等）交叉验证，准确度高，但不含每一行的行号索引。
- 外部 API 调研基于 2026-08-25 的公开 WebSearch 结果，各政府源（MDIC/Secex、DANE、Aduanas、ODEPA）的具体接口稳定性/鉴权要求需接入前实测。
- "协会是否有 API"判定为"无公开、可程序化、无需商业授权的 API"；个别协会可能有会员制内部数据门户，不计入。

---

## 📚 数据来源 & 成员产出索引

- code-reviewer（科迪）原始产出：代码库集成扫描任务已派发（team `engineering-source-audit`），逐文件 file:line 枚举待回传；本报告集成结论已由主理人交叉验证。
- 主理人（甄宇航）外部调研：MLA Statistics API、USDA FAS、EC Agri-food Markets API、Stats NZ SDMX、MDIC/Secex、DANE、Aduanas/ODEPA、各协会官网（ABIEC/IPCVA/USMEF/CELCAA/CMC/Chilecarne/Fedegan/AMIC/MIA）公开信息，WebSearch 2026-08-25。
- 代码证据文件：`mla_collector.py`、`new_zealand_adapter.py`、`uruguay_adapter.py`、`argentina_collector.py`、`canada_collector.py`、`usa_collector.py`、`fas_gats_collector.py`、`europe_collector.py`、`brazil_collector.py`、`b3_beef_stocks_adapter.py`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
