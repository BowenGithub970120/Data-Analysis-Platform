# ADR-004: 白名单条目"上游停更"型自动探测与自动解除

> 编号说明：team-lead 建议编号为 ADR-013，但 `docs/ADR/ADR-013-exception-handling.md` 已被占用（项目级 ADR 系列 001–024）。本 ADR 归入**工程保障系列**（现有 001–003），故延续为 ADR-004。如需并入项目级系列，请重命名为 `docs/ADR/ADR-025-*` 以避免重号。

## Status

Proposed（2026-09，待工程总监评审）

## Context

`freshness_scan.py` 的 `WHITELIST_TABLES: dict[str, str]`（line 78–119）是**写死的静态配置**。当新鲜度扫描判定某表为 CRIT 且该表在白名单中时（line 666–671 的 staleness 降级，以及 line 647–655 的 no_date_column 降级），状态被降级为 `WHITELISTED`（消除误报、保留可见性与倒退检测），但条目**必须人工删除**才能在上游恢复后回归 CRIT 监控。

例如 `europe.euro_milk_price`（line 118）原因写明"Eurostat agr_r_milkpr 自 2024 起停更……待上游恢复后移除此条目"。这意味着上游恢复发布后，需人工删行才能重新告警——与"零手动"目标相悖。

现有条目按可恢复性分四类（已结合代码核实）：

| 条目 | 类型 | 是否自动过期 |
| --- | --- | --- |
| `uruguay.inac_exportacion_mercados` | 设计性空源（unavailable=True，返空体） | **否**（静态） |
| `brazil.ipea_*`（11 表） | ipeadata.gov.br 整站不可达，DB 为最后真实返回 | **否**（需可达环境复核） |
| `brazil.ibge_slaughter_state` | trimestre 文本列无法自动解析 | **否**（静态已知例外） |
| `argentina.ipcva_precios_gancho/pie` | IPCVA 上游改版，date 列止于 2023-10 | 是（滞后可恢复） |
| `agridata.agridata_raw_milk_prices` | 上游滞后约 1 月（止于 2026-07-31） | 是（滞后可恢复） |
| `grace.grace_tws` | 本地 CSV 滞后（止于 2026-03-01） | 是（滞后可恢复） |
| `europe.euro_milk_price` | 上游停更（最新期=2024） | 是（**目标条目**） |

约束：扫描脚本为只读、cron/CI 驱动、退出码判定成败；必须保持高可用，不能被上游 API 故障拖垮。 `eurostat_agri.py` 的 `_slice_done` 已有 30 天 TTL（line 431–452），上游恢复后采集管线会在 ~30 天内把新数据拉进本地库——这正是观测型机制的天然前提。

## Decision

**采用方案 B（观测本地库 `max(date)` 是否突破"停滞上限"），不引入方案 A 的扫描期网络探针。**

1. `WHITELIST_TABLES` 类型扩展为 `dict[str, "WhitelistEntry | str]`，旧纯字符串值经 `_as_entry()` coerce 为 `WhitelistEntry(kind=STATIC)`，对既有 4 类完全向后兼容。
2. 新增 `WhitelistKind` 枚举：`STATIC / DESIGN_EMPTY / UNREACHABLE / STALE_RECOVERABLE`。仅 `STALE_RECOVERABLE` 参与自动过期；`DESIGN_EMPTY`/`UNREACHABLE` 永不自动过期。
3. 观测逻辑：复用扫描已计算的 `record["max_date"]`；对 `euro_milk_price` 这类 `period` 列（`"2024M12"`）无法被 `_parse_single_date` 解析、通用检测落到 `no_date_column` 的条目，在 `max_date` 计算处（line ~575）按条目声明的 `date_cols=("year","month")` 补算 `max_date`，使其回到 staleness 路径，与其他可恢复条目统一在 line 663–671 处理。
4. 自动解除采用**持久化移除**（非仅本次运行临时摘除）：运行时从 `_whitelist_auto_expired.json` 账本中排除已过期 key，账本记录 key/原因/上限/观测到的 max_date/过期时间，可审计、可人工回滚（删账本行或 `--restore-whitelist KEY`）。**不**在运行时改写 `.py` 源码（避免破坏 git 跟踪与 code-review 审计链路）。
5. fail-safe：观测失败（`max_date is None`/库不可读）、或 `observed <= stagnation_ceiling`、或探针/网络异常——一律**保守保留**白名单，绝不误判为"已恢复"。

## Consequences

- 容易：上游恢复后零手动——采集管线拉新数据 → 下次扫描观测到 `max_date > ceiling` → 自动摘除并回归 CRIT（退出码 1，CI 告警），账本留痕。
- 容易：采集与扫描的周期差（≤30 天，受 `_slice_done` TTL 约束）是可接受的延迟，符合 "扫描本就监控采集结果"的设计语义。
- 容易：零网络调用进入扫描循环，不引入上游 API 鉴权/超时/稳定性这一新故障面。
- 更难：需为新机制补回归测试（见设计报告第 7 节），且 `euro_milk_price` 的 `date_cols` 推导是针对该表的特例，需在测试中固化。
- 权衡：放弃了"上游恢复但采集尚未重跑时即感知"的能力（仅方案 A 具备）；但本场景中采集管线是上游恢复的既然后续动作，该能力非必需，换取了监控工具自身的高可用。

## Alternatives（备选）

- **方案 A — 扫描期调用上游探针**（如 Eurostat SDMX 查 `agr_r_milkpr` 最新期）：直接感知上游，但需在同步的 `main()` 中引入 async 网络调用、逐源写探针、承担上游 API 不可用时"监控器自身失稳"的反讽风险；且 `eurostat_agri.py` 已有 SDMX 客户端却为 async，复用需改造。 **否决**：收益不足以抵消对监控可靠性的侵蚀。
- **方案 A+B 混合（探针作为可选扩展点）**：为无本地库表可观测的源预留 `probe` 字段，本期不实现。保留为扩展点。
- **改写 `_parse_single_date` 支持 `YYYYMmm`**：可让 `euro_milk_price` 自然得到 `max_date`，统一所有 Eurostat 表到 staleness 路径，省去 `date_cols` 特例。但会改变全部 `period` 列的解析行为，可能给其他 annual Eurostat 表引入新 CRIT（范围外、回归风险高）。**否决**为本期方案，留作后续独立 ADR。
- **独立 `AUTO_EXPIRE_WHITELIST` 并行结构**：与 `WHITELIST_TABLES` 双源，易键空间漂移/遗漏。 **否决**：单一 `dict` + 结构化值是唯一真相源，更稳。
