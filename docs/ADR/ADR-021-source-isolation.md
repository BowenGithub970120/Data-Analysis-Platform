# ADR-021 数据源隔离铁律（Single-Source-Per-Table）

**状态:** Accepted **日期:** 2026-08-19

## Context（背景）

cattle_global 数据管线聚合巴西、阿根廷、墨西哥、巴拉圭、南非、韩国、日本等多国畜牧数据，来源多样（FAOSTAT、KREI、SENASICA、SENACSA、DAFF、e-Stat、MAGyP 等）。此前 FAOSTAT 适配器以整表 DELETE+INSERT 覆盖式写入本归属他源的表，且缺 source 不可变列，造成血缘污染、回滚困难。该风险已于 commit `c53d2d11` 整改（scoped DELETE `WHERE source='FAOSTAT'` + 写入 source 列 + 复合 UNIQUE 含 source）。后续代码审查又发现 `base_collector._clean_source_table` 整表 DELETE 不分 source（已修为 scoped）、`faostat_adapter._ensure_source_schema` 兜底不重建 UNIQUE（已 fail-fast）。为从机制上杜绝回归，确立数据源隔离铁律。

## Decision（决策）

确立 Single-Source-Per-Table 铁律约束清单：

① **库级命名空间**：国家 = `.db` 文件，库内可聚合多源表，但表级必须单源；② **表级不可变 source 列**：`source TEXT NOT NULL`，写入方固定、运行时不可改源；③ **复合唯一键含 source**：如 `UNIQUE(date, source, ...)`；④ **scoped DELETE**：清洗/同步用 `DELETE WHERE source='X'`，禁止整表 DELETE；⑤ **禁止跨源写入**：跨源数据落各自归属表。

## Consequences（后果）

- 正面：可审计血缘、易回滚单源、清晰溯源。
- 负面：多源须拆表、迁移成本上升。

## Compliance Boundaries（合规边界 / 豁免）

- `korea_hanwoo` 的 `price_krw_per_kg` / `grade` 恒空（FAOSTAT 不提供），待 KREI 价格源落地再拆 `korea_krei_prices` 表；
- 运维元数据表（`fetch_state`、`_meta`、`*_reports_index`）不计入铁律；
- MAGyP 命名空间只承载阿根廷官方数据，对比源停发即停发、不跨源拼凑（遵循 ADR-002）。

## Enforcement（强制手段）

- **架构评审清单**：PR 审查对照 4 项自查（② ③ ① ④）；
- **CI 断言**：pytest schema 校验（所有业务表必含 source 列且 UNIQUE 含 source）+ 静态 AST 扫描（多源表 DELETE 必含 `WHERE source=`，否则阻断合并）；
- **部署前检查三卡口**：source 列存在 / UNIQUE 含 source / 存量无 NULL 或非法源。

## References（引用）

- commit `c53d2d11`
- `deliverables/engineering-assurance/tech-debt-source-isolation-2026-08-19.md`
- `tech-debt-source-isolation-enhance-2026-08-19.md`
