# 技术债评估 — 全量 vue-tsc 400 个类型错误（工作流 5）

**日期**：2026-07-30 **工作流**：工作流 5 · 技术债评估 **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Tessa（测试专家）、Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：全量 `pnpm type-check` 共 **400 个 TS 错误**。经四角色交叉评估，约 **93%（~370 个）源于共享类型/接口契约设计缺陷**，仅约 30 个属功能级 null 安全/逐行误写。债以"测试基础设施契约"与"前后端 DTO 命名契约"两类为主。
- **严重度分布**：🔴严重 2 个主题 / 🟠高 4 个主题 / 🟡中 6 个主题 / 🟢低 2 个主题（合并为 14 个修复主题，覆盖原 50 个条目视角与全部 400 错误）。
- **阻塞 / 非阻塞**：含 **2 个 🔴 运行时正确性 bug**（PSD 拉取响应静默成功、对话框打开即崩），需 P0 止血；其余为编译期类型阻塞，不直接影响线上运行但令 CI 长期红、掩盖真实回归。
- **最高杠杆**：抽共享 `makeGlobal()` 一处可消除 **318 处（80%）** 错误；PSD 字段对齐 2 行可堵一个 🔴 静默 bug。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（债量巨大但不全阻塞功能，2 个 🔴 运行时 bug 需立即修） |
| 阻塞项数量 | 2 个 🔴 运行时正确性 bug + 约 370 个编译期类型错误 |
| 关键行动项 | 5 条（P0×3 / P1×2，详见行动清单） |
| 建议下一步 | 先阶段 0 止血（P0 两 🔴），再阶段 1 机械清零 80% 测试债（makeGlobal 抽离），随后逐处对齐 + 架构归一化层根治 |

---

## 🔍 债务清单 + 优先级

> 优先级公式：`Priority = (Impact + Risk) × (6 - Effort)`。Impact/Risk/Effort 均 1–5。原始 50 个条目视角（Cody 21 + Archi 11 + Tessa 9 + Docu 9）已按根因归并为 14 个修复主题。

| # | 优先级 | 修复主题 | 原始 ID | 严重度 | 影响面（错误数） | 修复方向 | I | R | E | P |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴 | PSD 拉取响应字段对齐 + JSDoc | C1 / A4 / D1 | 🔴严重 | cattle-global-scripts.ts:125（2）+ 运行时静默成功 | `result.success/message`→`result.status/error_message`；接口补逐字段 JSDoc | 5 | 2 | 1 | **35** |
| 2 | 🔴 | user-role-dialog 缺 onOpen handler | C21 | 🔴严重 | user-role-dialog.vue:16（1）+ 运行时打开即崩 | 定义 `function onOpen()` 预选当前角色，或改绑现有 handler | 4 | 2 | 1 | **30** |
| 3 | 🟠 | snake↔camel 逐处字段对齐（快赢） | C3/C16/C17/C18/C20 | 🟠高 | usePermission(2)+USDA图表(4)+上传提示(3)（9） | 改 camelCase：`role_code`→`roleCode`、`domestic_consumption`→`domesticConsumption`、`beginning_stocks`→`beginningStocks`、`ending_stocks`→`endingStocks`、`routes_created`→`routesCreated` 等 | 4 | 2 | 2 | **24** |
| 4 | 🟠 | 前后端 DTO 契约校正 | A3/A5/A6/D3/D4/T6 | 🟠高 | SqlExecuteRequest(3)+DictListItem(1)+AlertRuleCreate(1)+other-api(1)（6） | `SqlExecuteRequest` 补 `sql` 字段；拆分 `DictCreateItem`/`DictUpdateItem` 读写 DTO；放宽 `AlertRuleCreateInput` 字面量联合 | 3 | 3 | 2 | **24** |
| 5 | 🟠 | 共享测试工厂 makeGlobal 抽离 | A1/T1/D2/T3/T7\* | 🟠高 | 318（80%）+ 级联 TS2769(11)+TS2741(3) | 抽 `src/test-utils/makeGlobal.ts`（`export function makeGlobal(): GlobalMountOptions`），删 9 处副本，补 `test-utils/README.md` | 5 | 2 | 3 | **21** |
| 6 | 🟠 | country-aggregator 日本/贸易维度接线 | C5/C6/A11 | 🟠高 | country-aggregator.ts:310（2 缺字段）+ japan-estat-extractor.ts:286（1） | 接线 `extractJapanEstatAll`→`japanEstatProduction`；实现/临时可选 `tradeByDimension`；`TradeFlowItem` 形状映射 | 4 | 3 | 3 | **21** |
| 7 | 🟡 | usePermission Supabase 生成类型 stale | C2 | 🟡中 | usePermission.ts:60/62（2） | `supabase gen types typescript` 重生成 `types/supabase.ts`；短期 `as any` 兜底 | 3 | 2 | 2 | **20** |
| 8 | 🟡 | 图表 option ECBasicOption\|null 空安全 | C13/C14/C15/A9 | 🟡中 | CountryDownstreamSection（8）+ use-country-downstream-charts(2)+use-production-charts(1) | 调用处 `?? {}` 兜底，或 builder 保证非空返回；补可空性 JSDoc | 3 | 2 | 2 | **20** |
| 9 | 🟡 | mock 返回类型 null 字面量 | T2/A7 | 🟡中 | auth-api(8)+other-api(1)+quant-views(3)（12） | hoisted mock 对象标联合类型 `{data: T\|null; ...}`；或抽 `createSupabaseMock()` | 3 | 2 | 2 | **20** |
| 10 | 🟡 | WrapperLike.props() 类型收窄 | T4/A8 | 🟡中 | art-watermark-ruser.test.ts（10） | `as VueWrapper` 或 `findComponent(Comp).props()` 保留组件类型 | 3 | 2 | 2 | **20** |
| 11 | 🟡 | hooks 测试缺字段/afterEach | T5/T7 | 🟡中 | hooks.test.ts（4：缺 enabled/order×3 + afterEach 未导入×1） | 补全对象字段 / 抽 fixture factory；补 import | 3 | 2 | 2 | **20** |
| 12 | 🟡 | snake↔camel 归一化层（根治） | A2/D6/D9 | 🟡中 | 系统性（未测路径更大） | 引入响应归一化层（api 模块 parseResponse 做 snake→camel）；以 openapi.json 为权威生成 `api.d.ts`；写命名约定规范 | 5 | 4 | 4 | **18** |
| 13 | 🟢 | use-usda-psd slaughter_total 不存在 | C19 | 🟢低 | use-usda-psd-charts.ts:107（1） | 删"屠宰合计"序列，或确认数据源后补字段 | 2 | 2 | 2 | **16** |
| 14 | 🟢 | 单行级快赢批 | C4/C7/C8/C9/C10/C12/T8/T9 | 🟢低 | 8 处零碎 | ArrayBuffer 泛型、ColumnOption<never> 显式泛型、watermarkVisible 默认、缺 unit、4 参调用、value:number、vm.setup 守卫 | 2 | 1 | 1 | **15** |

\* 主题 5 的 `T7`（hooks 缺 afterEach）已并入主题 11，避免重复计数。

---

## 🛠️ 分阶段修复计划

### 阶段 0 — 止血（P0，目标 1 天内）

- **#1 PSD 字段对齐 + JSDoc**（Cody 主导，Docu 补文档）→ 堵 🔴 静默成功 bug
- **#2 user-role-dialog onOpen**（Cody）→ 堵 🔴 运行时崩溃
- **#14 单行级快赢批**（Cody）→ 一次性消 ~8 个零碎错误
- **产出**：消除 2 个运行时 bug + ~10 编译错误，CI 从"红且危险"转为"红但安全"。

### 阶段 1 — 机械清零 80%（P0/P1，目标 2–3 天）

- **#5 抽共享 makeGlobal()**（Archi 设计 + Tessa 替换 9 处 + Docu 写 README）→ 单点消除 318 处（80%）+ 级联 14 处
- **#7 Supabase 生成类型重生成**（Cody）
- **#8 图表 option ?? {} 兜底**（Cody）
- **#9 mock 联合类型标注**（Tessa）
- **#10 WrapperLike 收窄**（Tessa）
- **#11 hooks 测试补全**（Tessa）
- **产出**：全量错误从 400 降至约 ~40（剩余为生产代码逐处对齐 + 需设计项）。

### 阶段 2 — 逐处对齐 + DTO 契约（P1，目标 1–2 天）

- **#3 snake↔camel 逐处字段对齐**（Cody）→ 解 9 处生产代码隐患
- **#4 前后端 DTO 校正**（Archi 决策字段名 + Cody 改类型）→ 解 6 处 + 解除 AlertRule/Dict/SQL 控制台契约漂移
- **#13 slaughter_total 处置**（Cody）
- **产出**：生产代码类型错误基本清零；解除多处字段取不到值的隐性 bug（权限判定、USDA 图表缺线、上传提示失真）。

### 阶段 3 — 数据接线（P1/P2，目标 2–3 天）

- **#6 country-aggregator 日本 ESTAT / 贸易维度接线**（Cody + Archi）→ 补齐 `japanEstatProduction`/`tradeByDimension`，激活日本图表与贸易维度视图
- **产出**：cattle-global 数据完整性达标，相关 TS2739 消除。

### 阶段 4 — 架构治理（P2，目标 3–5 天，根治防再犯）

- **#12 snake↔camel 归一化层 + openapi 生成**（Archi 主导，Docu 写规范）→ 一次性根治系统性命名债，防止 Role/UploadResponse/USDA 类问题复发
- **产出**：从"逐处打补丁"升级为"约束驱动"，未来新增 API 不再漂移至 snake/camel 错位。

---

## 📊 投入产出预估

| 阶段 | 工作量（人天） | 消除错误数 | 关键收益 |
| --- | --- | --- | --- |
| 阶段 0 止血 | ~1 | ~10 + 2 运行时 bug | 消除最危险的两个 🔴 正确性 bug |
| 阶段 1 机械清零 | ~2.5 | ~360（90%） | makeGlobal 抽离单点消 318，CI 转绿可期 |
| 阶段 2 逐处对齐 | ~1.5 | ~16 | 解除生产代码隐性字段 bug |
| 阶段 3 数据接线 | ~2.5 | ~3 + 数据完整性 | 日本/贸易维度图表可用 |
| 阶段 4 架构治理 | ~4 | 预防未来漂移 | 根治系统性债，ROI 长期最高 |
| **合计** | **~11.5** | **400 → <30（仅剩需设计项）** | 1 周可快速清零 90%，2 周基本全清 + 根治 |

> 注：阶段 1 的 makeGlobal 抽离是 ROI 拐点——一处改动即消 80% 错误，建议最先排期。阶段 4 虽公式优先级（P=18）偏低，但 Impact=5 且为系统性根因，列为 P2 长期投资。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修 `cattle-global-scripts.ts:125` 的 `success/message`→`status/error_message`，并给 `UsdaPsdPullResult` 补逐字段 JSDoc | Cody + Docu | P0 | 阶段 0 |
| 2 | 在 `user-role-dialog.vue` 定义缺失的 `onOpen` handler（预选当前角色） | Cody | P0 | 阶段 0 |
| 3 | 抽 `src/test-utils/makeGlobal.ts`（`GlobalMountOptions` 返回），删 9 处副本 + 补 README | Archi + Tessa + Docu | P0 | 阶段 1 |
| 4 | snake↔camel 逐处字段对齐（usePermission / USDA / 上传响应共 9 处） | Cody | P1 | 阶段 2 |
| 5 | 校正前后端 DTO 契约（`SqlExecuteRequest.sql` / 拆分 Dict 读写 DTO / 放宽 AlertRuleCreate 字面量） | Archi + Cody | P1 | 阶段 2 |
| 6 | 重生成 Supabase 类型 + 图表 option `?? {}` 兜底 + mock 联合类型 + WrapperLike 收窄 + hooks 测试补全 | Cody + Tessa | P1 | 阶段 1 |
| 7 | country-aggregator 接线日本 ESTAT / 贸易维度抽取 | Cody + Archi | P2 | 阶段 3 |
| 8 | 引入 snake↔camel 归一化层 + 由 openapi.json 生成 `api.d.ts` + 写命名约定规范 | Archi + Docu | P2 | 阶段 4 |

---

## ⚠️ 待完善 / 已知局限

- 本报告为**静态类型债评估**，未运行测试套件验证修复后行为；阶段 1 机械清零后需复跑 `pnpm test` 确认挂载行为不变。
- 主题 12（归一化层）的 Risk=4 较高，需在动手前与后端确认真实响应形态（snake vs camel），避免归一化方向选错放大错误。
- `cattle-global-scripts.ts:125` 的 `success`/`message` 旧字段是否仍有其它消费方未穷举，需 grep 全仓确认后再改。
- 印度数据源删除相关的类型错误（前序任务已清零）不在本次范围；本次 400 错误均与其无关。
- 团队成员未实际修改任何文件，仅产出评估清单；落地需另开实施流程。

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：非测试文件代码债 21 项（C1–C21），覆盖 PSD 字段错配、usePermission 归一化、country-aggregator 接线、ECBasicOption 空安全、snake↔camel 逐处、user-role-dialog 缺 handler 等；严重度 4🔴/4🟠/13🟡。
- **Archi（架构师）原始产出**：架构债 11 项（A1–A11），核心结论 93% 错误归因共享类型/契约缺陷；最高杠杆 A1（makeGlobal 抽离消 318 处）、A2（snake↔camel 归一化根治）。修正了 Tessa 对 GlobalMountOptions 库类型的误判。
- **Tessa（测试专家）原始产出**：测试债 9 项（T1–T9），364 处测试文件错误分布 13 文件；核心债 T1（GlobalMountOptions 样板 318 处，占 87%），并识别级联 TS2769 11 处。
- **Docu（技术文档师）原始产出**：文档债 9 项（D1–D9），结论文档债为 400 错误绝对主因（D2 独占 85.5%）；最优先 D1（UsdaPsdPullResult JSDoc，Effort=1 即止血）、D2（makeGlobal 文档）、D6（命名约定总纲）。指出仓库已有 `docs/guides/api-contract.md` 等，建议增订而非重建。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
