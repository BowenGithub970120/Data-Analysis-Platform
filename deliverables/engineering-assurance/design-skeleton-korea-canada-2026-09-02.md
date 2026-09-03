# 设计骨架草稿：韩国 S2/S3/S4 跨源接线 + 加拿大 4 表前端接线

**日期**：2026-09-02 **工作流**：系统设计（骨架草稿 / 工作流 2 变体） **参与成员**：主理人（Zhen）起草骨架；**Archi（架构师）因账号配额受限（429，重置窗口 2026-09-03 01:05 UTC+8）未产出正式结论**——本文档中所有「设计决策 / ADR-004 / 跨源降级方案」均为**待 Archi 正式填充的占位骨架**，非权威结论。

> ⚠️ **状态声明**：本文件是「主理人搭建的脚手架」，用于让 Archi 配额恢复后直接填充正式设计，不替代 Archi 的架构产出。所有标注 `【待 Archi 确认】` 的条目须在 01:05 后由 Archi 落定。

---

## 📌 TL;DR（执行摘要）

- 本文档为 2 项**设计类非阻塞任务**的骨架（源自 `root-cause-e2e-gaps-2026-09-02.md` 行动项 5/6），目的在于把「待成员交叉复核」的两块先结构化，明天 Archi 恢复即可接手。
- **韩国的现状已实测摸清**：`fetcher.ts` 的 `CountryMetaSet.korea` 已声明 S2/S3/S4 指标源标签（slaughter/inventory/production→FAOSTAT，price/futures/trade→COMTRADE），但 `CROSS_SOURCE_FILTERS.korea` **仅挂了 Comtrade 两表、缺 FAOSTAT 过滤器** → S2/S3/S4 无数据源落地。
- **加拿大的 4 张表 schema 已实测**：均为 StatCan cube 统一形态（REF_DATE 混合月/年 + 一个分类维度列 + value REAL），前端零引用，需 extractor + card + label 接入。
- 严重度分布：🔴0 / 🟠0 / 🟡2（设计类非阻塞，已在根因报告中列为 P1）。
- 阻塞项：0（不影响当前已修复的 4 项出图）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 骨架草稿（待 Archi 正式设计，非最终结论） |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（均为设计类，待 Archi 填充） |
| 建议下一步 | 2026-09-03 01:05 UTC+8 Archi 配额恢复后：① 定稿韩国跨源降级设计 ② 产出加拿大 4 表 ADR-004 + extractor 实现 |

---

## 🅰️ 任务 A — 韩国 S2/S3/S4 跨源接线（含口径标注）

### A.1 现状（实测事实，非待确认）

| 观测点 | 实测结果 | 来源 |
| --- | --- | --- |
| `CROSS_SOURCE_FILTERS.korea` | 仅 2 条 Comtrade：`comtrade_trade`(reporter_name='韩国')、`comtrade_trade_by_partner`(reporter_name='韩国')；**无 FAOSTAT 过滤器** | `src/utils/cattle-global/fetcher.ts:260-268` |
| `CountryMetaSet.korea` | 已声明 6 指标源标签：price=月度/COMTRADE/吨、slaughter=年度/FAOSTAT/头、futures=月度/COMTRADE/吨、inventory=年度/FAOSTAT/头、production=年度/FAOSTAT/头、trade=月度/COMTRADE/吨 | `fetcher.ts:380-387` |
| S5（imports） | 已修复落地（korea_imports 105 行，Comtrade 投影） | 根因报告 Gap 1 |
| S2/S3/S4 | 指标元数据中声明了 FAOSTAT 源，但 fetcher 未配置 FAOSTAT 过滤 → 无数据拉取 → 前端对应 section 空 | 推断自 A.1 上两行 |

**结论（事实层）**：韩国的「跨源元数据声明」已就绪（口径标注的 `source` 字段已在 meta 中），缺口是**实际拉取链路的 FAOSTAT 过滤器缺失** + 前端 section 未消费这些跨源序列。

### A.2 设计决策点（【待 Archi 确认】）

1. **FAOSTAT 过滤器补齐**：在 `CROSS_SOURCE_FILTERS.korea` 增加 FAOSTAT 条目（reporter/item 维度，对齐 `comtrade` 写法）。需确认 FAOSTAT 适配器中韩国的 item 编码映射。
2. **Section→指标映射**：确认 S2/S3/S4 与 meta 的对应关系（假设：S2=price，S3=inventory，S4=futures；S1=production+slaughter；S5=trade+imports——**以组件 `ORIGINAL_ORDER` 实际顺序为准**）。
3. **口径标注（防误判官方）**：每个跨源 chart 必须展示 `meta.source` 标签 + 「跨源估算，非韩国官方口径」徽标；**禁止**把 FAOSTAT/COMTRADE 序列伪装成本土官方数据。
4. **降级策略**：FAOSTAT/Comtrade 拉取失败时，section 显式空态 + 「数据待补（跨源）」提示，**不得静默填空或回退到错误源**。

### A.3 草案骨架（占位，待 Archi 填充）

```typescript
// fetcher.ts — CROSS_SOURCE_FILTERS.korea 拟增补（示意，非最终）
korea: [
  { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '韩国' },
  { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '韩国' },
  // 【待 Archi 确认】FAOSTAT 过滤器（item 编码映射）
  { sourceDb: 'faostat', tableName: 'faostat_trade', column: 'reporter', value: 'Korea' }, // 示意
],
```

- **口径徽标组件**：建议复用现有 source-label 渲染逻辑（若存在），或在 `midstream-labels.ts` 增加 `cross-source` 标记。
- **降级开关**：参考 `country_adapter_base` 的 `should_skip_api_call` / 静默失败红线（ADR-001 SILENT-ZERO-GUARD），跨源缺失必须显式报错而非假成功。

### A.4 验收标准（草案）

- [ ] `CROSS_SOURCE_FILTERS.korea` 含 FAOSTAT 过滤器且能拉到韩国序列
- [ ] 韩国 Tab S2/S3/S4 显示 FAOSTAT/COMTRADE 派生序列
- [ ] 每个跨源 chart 可见源标签 + 「非官方口径」徽标
- [ ] FAOSTAT 不可达时 S2/S3/S4 显式空态提示，无静默填空

---

## 🅱️ 任务 B — 加拿大 4 表前端接线（ADR-004 待产）

### B.1 实测 Schema（4 张表，来自 `cattle_canada.db`）

| 表 | 行数 | REF_DATE 粒度 | 分类维度列 | 数值 | 备注 |
| --- | --- | --- | --- | --- | --- |
| `cattle_beef_trade` | 1440 | 月度 `YYYY-MM` | `Stocks_of_imported_meats`（牛肉品类） | `value` REAL（Tonnes） | 进口肉库存，按品类 |
| `cattle_supply_balance` | 10296 | **年度** `YYYY` | `Farm_type` + `Country_of_birth` | `value` REAL（units/Farm operators） | 供给平衡，多维 |
| `cattle_farm_meat_prod` | 3624 | **年度** `YYYY`（最早 1920） | `Livestock_estimates` + `Livestock`（Cattle/Calves） | `value` REAL（Head, thousands） | 农场肉类产量 |
| `frozen_meat_stocks` | 15600 | 月度 `YYYY-MM` | `Type_of_meat`（含 Pork 等非牛） | `value` REAL（Tonnes） | 冷冻肉库存，含猪肉 |

**统一形态结论**：4 表均为 StatCan cube 模式——`REF_DATE`(TEXT, 月/年混合) + `GEO`(恒 'Canada') + 1~2 个分类维度 + `UOM/UOM_ID/SCALAR_*` 元数据 + `value`(REAL) + `row_hash`。**无独立日期列**，时间键即 `REF_DATE`，需按粒度分别归一化（`_detect_date_column` 优先级规则见项目记忆）。

### B.2 归属 S1–S5 假设（【待 Archi 确认】）

| 表                      | 假设归属                   | 理由                                  |
| ----------------------- | -------------------------- | ------------------------------------- |
| `cattle_farm_meat_prod` | S1（生产）                 | 农场肉类产量，年度，Cattle/Calves     |
| `cattle_supply_balance` | S1（供给平衡）或独立供给卡 | 年度供给，多维                        |
| `cattle_beef_trade`     | S5（贸易/库存）            | 进口肉库存，月度                      |
| `frozen_meat_stocks`    | S5（库存）或 S3（库存）    | 冷冻肉库存，月度；含非牛→需过滤或分卡 |

> 注：`frozen_meat_stocks` 含 Pork 等非牛品类，接线时须**按 `Type_of_meat` 过滤牛肉**或单独成卡，避免污染牛类口径。

### B.3 Extractor 设计草案（占位）

- **通用 StatCan cube extractor**：因 4 表形态统一，建议抽一个共享 extractor（输入：表名 + 维度列名 + REF_DATE 粒度 + 牛肉过滤条件），而非 4 个专属函数。
- **日期归一化**：月度表 → `period_norm='YYYY-MM'`；年度表 → 仅年份（参考 IBGE `period_norm` 兜底逻辑，勿放日级列前）。
- **接入点**：`use-midstream-cards.ts` 的 `ORIGINAL_ORDER` 增加 canada 的 card key；`midstream-labels.ts` 增加标签；走通用组件 `createGenericCountrySections`（非专属 Composite，与报告 Gap「加拿大」章节一致）。
- **端点**：`canada_router` 端点已存在，extractor 直接消费，无需新后端。

### B.4 ADR-004（占位，待 Archi 正式产出）

- **标题（拟）**：ADR-004 加拿大牛类 4 表前端接线与 StatCan cube 通用抽取
- **状态**：Draft（待 Archi 落定）
- **决策**：采用通用 StatCan cube extractor + 按表配置维度/粒度/牛肉过滤；非牛品类（如 frozen_meat_stocks 的 Pork）隔离或过滤。
- **权衡**：通用 extractor 降重复，但需谨慎处理混合粒度与多维展开。

### B.5 验收标准（草案）

- [ ] 4 表均有 extractor 且经通用组件出图
- [ ] 混合月/年粒度 REF_DATE 正确归一化，无新鲜度误报
- [ ] `frozen_meat_stocks` 非牛品类已隔离/过滤，牛类口径纯净
- [ ] `ORIGINAL_ORDER` + `midstream-labels` 已加 canada card key 与标签
- [ ] 5 张非牛类 `statcan_*` 仍保持只读遗留、未被误接（lead 决策）

---

## ✅ 行动清单（按优先级）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 韩国 S2/S3/S4：补 FAOSTAT 跨源过滤器 + section 消费跨源序列 + 口径徽标 | Archi（设计）→ 主理人（实现） | P1 | 配额恢复后（01:05 UTC+8） |
| 2 | 加拿大 4 表：实测 schema 已就绪，产出 ADR-004 + 通用 StatCan cube extractor + card/label 接入 | Archi（设计）→ 主理人（实现） | P1 | 配额恢复后 |
| 3 | 两份设计经 Cody 代码审查 + Tessa 测试策略补充后合入 | Cody / Tessa | P2 | 实现阶段 |

---

## ⚠️ 待完善 / 已知局限

- **本文件非权威设计**：所有 `【待 Archi 确认】` 条目、A.3/A.4/B.3/B.4 占位内容，须在 Archi 配额恢复（2026-09-03 01:05 UTC+8）后由 Archi 正式产出并替换。
- **FAOSTAT 韩国 item 编码**：A.2-1 的过滤器需 Archi 与 FAOSTAT 适配器核对韩国 reporter/item 映射，本文仅为示意。
- **Section 顺序**：A.2-2 / B.2 的 S1–S5 归属为假设，须以 `use-midstream-cards.ts` 的 `ORIGINAL_ORDER` 实际顺序校准。
- **不阻断当前出图**：4 项 P0（Gaps 4/2/1-S5/3）已修复验证，本骨架不影响其上线。

---

## 📚 数据来源 & 成员产出索引

- 主理人实测证据：`cattle_canada.db` PRAGMA（`cattle_beef_trade`/`cattle_supply_balance`/`cattle_farm_meat_prod`/`frozen_meat_stocks` schema + 行数）；`src/utils/cattle-global/fetcher.ts:260-268`（`CROSS_SOURCE_FILTERS.korea`）、`:380-387`（`CountryMetaSet.korea`）
- Archi（架构师）原始产出：**待 2026-09-03 01:05 UTC+8 配额恢复后填充**（含韩国跨源降级设计 + 加拿大 4 表 ADR-004）
- Cody / Tessa 交叉复核：**待实现阶段补充**

---

> 本文档由工程保障团队主理人（Zhen）起草骨架，关键架构决策请由 Archi 正式落定后由人类工程负责人复核。
