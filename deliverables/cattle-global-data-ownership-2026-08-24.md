# Global Cattle 数据源-数据库归属规范（权威）

> 确立日期：2026-08-24 ｜ 语义由用户定义并确认适用范围：`data/cattle_global/` 全部数据库

## 一、核心语义（用户定义，不可违背）

```
国家 ── 该国家内的数据源 ── 数据表
```

1. **"数据源" = 该国家内的数据源**（该国本土机构/官方来源），数据落入该国数据库
2. **没有国别区分的全球性数据源**（如联合国 FAO、UN Comtrade、气候机构）→ **单独归类一个数据库**，不按国家拆分、不复制进国家库
3. **单一数据表禁止混入多个数据源**（一表一源）
4. 除非必要，**不改变数据库结构**；任何删除/迁移必须先完整备份

## 二、库归属清单

### A. 全球性数据源 → 单独数据库（含所有国家/无国别）

| 数据库 | 数据源 | 现状 |
| --- | --- | --- |
| cattle_comtrade.db | UN Comtrade（所有国家） | ✅ 不变（comtrade_trade 5365 行 + comtrade_trade_by_partner 74540 行） |
| cattle_fao.db | FAOSTAT（联合国 FAO） | ✅ 码表 + fao_prices；**待决策：4 国 QCL 数据是否迁入**（见边界点 1） |
| cattle_climate.db | 气候/环境（全球，无国别） | ✅（含 grace/gee/pasture 系列） |
| cattle_global.db | OECD / IMF（全球） | ✅（oecd_meat_consumption；imf_weo 空表待排查） |
| cattle_mla.db | MLA（保持现有独立库） | ✅ |

### B. 国家库 → 仅该国家本土数据源

| 数据库                 | 本土数据源                            | 备注                       |
| ---------------------- | ------------------------------------- | -------------------------- |
| cattle_argentina.db    | MAGyP / IPCVA / MAG                   | 冻结表按 ADR-002           |
| cattle_brazil.db       | IBGE / CEPEA / SECEX / B3 / IPEA      |                            |
| cattle_usa.db          | USDA / AMS / ERS / NASS / MARS / CFTC |                            |
| cattle_uruguay.db      | INAC                                  | usd_acumulado 待补         |
| cattle_japan.db        | e-Stat / MAFF                         | japan_estat_trade 待补全   |
| cattle_australia.db    | ABS                                   | MLA 已归一至 cattle_mla.db |
| cattle_canada.db       | StatsCan / CFIA                       |                            |
| cattle_uk.db           | AHDB                                  |                            |
| cattle_new_zealand.db  | MPI / StatsNZ                         |                            |
| cattle_korea.db        | KREI                                  | ⚠️ 见边界点 1              |
| cattle_mexico.db       | SENASICA                              | ⚠️ 见边界点 1              |
| cattle_paraguay.db     | SENACSA                               | ⚠️ 见边界点 1              |
| cattle_south_africa.db | DAFF                                  | ⚠️ 见边界点 1              |

## 三、边界点（待用户决策，未擅自改动）

### 边界点 1：4 国 8 张 FAOSTAT 数据表 —— ✅ 已解决（2026-08-24 选项 A 执行）

| 库.表                                                                      | 行数    | 数据源  |
| -------------------------------------------------------------------------- | ------- | ------- |
| ~~cattle_korea.db~~.korea_hanwoo / korea_inventory                         | 64 / 64 | FAOSTAT |
| ~~cattle_mexico.db~~.mexico_slaughter / mexico_inventory                   | 64 / 64 | FAOSTAT |
| ~~cattle_paraguay.db~~.paraguay_slaughter / paraguay_inventory             | 64 / 64 | FAOSTAT |
| ~~cattle_south_africa.db~~.south_africa_slaughter / south_africa_inventory | 64 / 64 | FAOSTAT |

**已执行（选项 A）**：8 表迁移至 `cattle_fao.db`（行数校验一致），国家库删除原表（剩 `_fetch_state` + `crawl_checkpoint`）。写入路径：4 个适配器（korea_krei/mexico_senasica/paraguay_senacsa/south_africa_daff）内嵌 FAOSTAT sync **已移除**，统一由 `FAOCollector` 调 `run_faostat_sync` 写 fao 库。备份：桌面 `cattle_global_faostat_migration_20260824/`（5 库）。治理校验升级至 **24 项全过**。

### 边界点 2：FAOSTAT Trade 表规划落位

代码已就绪（faostat_adapter.py Trade 域），**尚未建表/灌数**（FAO 侧 403 阻塞中）。按规范语义应落 **cattle_fao.db**（FAO 单独归类），而非早期规划的 cattle_comtrade.db。

## 四、约束与铁律

- 单一表内禁止混入多数据源（行级需可溯源，必要时加 source 列）
- 删除/迁移前先完整备份（`cp -r` / sqlite backup API）至桌面
- 治理校验：`backend/scripts/check_cattle_governance.py`（24 项）作为守门检查
