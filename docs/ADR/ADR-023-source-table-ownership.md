# ADR-023 源→表所有权（Source-to-Table Ownership）

**状态:** Accepted **日期:** 2026-08-27

## Context（背景）

审计与 ADR-021 均指出：共享库（如 `usa.db` 60 表 / 10 源、`climate.db` 43 表 / 10 源）虽库级按国家/主题聚合，但表级归属不显式，导致「共享库掩盖逐源真相」——无法快速回答 "这张表到底是哪个源写的""某源到底拥有哪些表"。此前的 FAOSTAT 替代表污染即源于此。

## Decision（决策）

基于 SOURCE_CATALOG 显式建立**源→表所有权**：

- 每个源在 `SourceSpec.owned_tables` 中声明其拥有并写入的表；
- 提供正向查询 `tables_owned_by(source)` 与反向查询 `source_owning_table(table)`；
- `infrastructure/ownership.py` 暴露 `resolve_table_owner` / `list_source_tables` / `ownership_matrix`，供审计、UI、采集器写权校验使用；
- 子采集器（如 `nass_cattle_inventory`、`pasture_ndvi`）通过 `parent` 字段归属父源，表所有权归于父源（如 `usa` / `climate`），避免碎片化。

## Consequences（后果）

- 正面：任一表可追溯到真实拥有源；采集器写前可校验"是否写自己拥有的表"；审计一键出矩阵。
- 负面：所有权声明需随采集器演进维护（已随 SOURCE_CATALOG 动态构建，成本低）。

## Compliance / Enforcement

- 采集器写入某表前，建议校验 `resolve_table_owner(table) == 当前源`（或属 `parent`）；
- 反向查询用于 freshness_scan 表缺失守卫的归属判定，消除"孤儿表/冒名表"。

## References

- `backend/src/apps/crawler/cattle_global/infrastructure/ownership.py`
- ADR-021（Single-Source-Per-Table）、ADR-022（SOURCE_CATALOG）
