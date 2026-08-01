# project-structure-audit.html 内容准确性审查报告

**日期**：2026-07-29 **工作流**：综合审计审查（代码审查 + 架构审查） **参与成员**：Cody（代码审查师）、Archi（系统架构师） **被审查文件**：`project-structure-audit/project-structure-audit.html`

---

## 📌 TL;DR

- 整体结论：报告**基本准确**，但 **7 个问题存在偏差**，其中 1 个 P0 已过时（已修复）、2 个 P0 数据需修正、5 个 P1/P2 因清理操作状态已变化
- 严重度分布：🔴严重偏差 2 项 / 🟠高偏差 3 项 / 🟡中偏差 2 项
- 无需阻塞项，但建议更新报告后重新发布

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                  |
| ---------- | --------------------------------------------------------------------- |
| 整体评级   | 🟡 基本准确，需修正 7 处                                              |
| 完全准确   | 8 / 21 项（含 DDD 域数量、功能散落、数据清洗、ocr_libs 等）           |
| 部分偏差   | 10 / 21 项                                                            |
| 已过时     | 3 / 21 项（P0 #6、P2 #15 的 artifacts/\_backup、P1 #12 的 artifacts） |
| 建议下一步 | 修正 7 处偏差后重新发布报告                                           |

---

## 🔍 逐项审查结果

### P0 问题（6 项）

| # | 问题 | 结论 | 偏差详情 |
| --- | --- | --- | --- |
| **P0 #1** | backend/modules/ 空壳 | ⚠️ 部分准确 | `easyxt_core/` **不是空壳**（含 alpha_factors 12KB + easy_xt_adapter 5KB 实质代码）；`factor_engine/` 和 `work_nodes/` 含空子目录嵌套，非"仅 **init**.py"。报告需将 easyxt_core 从"空壳"列表中移除 |
| **P0 #2** | 同类功能散落三处 | ✅ 准确 | crawler 和 backtest 确实 Legacy + DDD 双轨并存，描述准确 |
| **P0 #3** | api/repositories 重叠 | ⚠️ 部分准确 | 实际仅 **4 个同名文件**（非 10 个）：beef-crawler.ts、datacenter.ts、field-perm.ts、market-sktime.ts。其余 6 个 repositories 文件在 api/ 中无同名。核心问题应为"两套数据访问模式并存" |
| **P0 #4** | .db 跨三处重复 | ⚠️ 需修正 | `database/data/` **根本没有 .db 文件**。仅 `cattle_global.db` 一处同名（data/app/ 48KB vs data/cattle_global/ 208KB）。报告此部分数据需彻底修正 |
| **P0 #5** | scripts/ 80+ 脚本 | ✅ 准确 | 实际 **105 个**（比报告更严重），\_v2/\_v6 多版本 4 组确认 |
| **P0 #6** | 根目录审计文件夹 | ❌ 已过时 | 3 个文件夹（cattle-global-e2e-audit/、final-audit-_、naming-convention-audit-_）**已于 2026-07-29 清理操作中全部删除**。此问题已修复，应降级或移除 |

### P1 问题（6 项）

| # | 问题 | 结论 | 偏差详情 |
| --- | --- | --- | --- |
| **P1 #7** | composables/hooks/logic 三处分散 | ⚠️ 部分准确 | composables 实际 **10 个**（非 9 个），新增了 marketFilterTypes.ts。use-field-perm.ts 与 useFieldPerm.ts 同名重复确认存在 |
| **P1 #8** | 数据清洗逻辑散落 | ✅ 准确 | utils/cattle-global/ 下 data-cleaner、extractors、aggregator、fetcher 等均确认存在 |
| **P1 #9** | ocr_libs vendored 依赖 | ✅ 准确 | 含 PIL/numpy/torch/easyocr 等完整 Python 包 + ML 模型文件，约 100+ MB |
| **P1 #10** | database/ 混杂职责 | ⚠️ 部分准确 | 3 个 JSON（minerva_config、rag_index、static_config）和 .db 文件**已清理**。但仍承担初始化脚本 + 配置 JSON（2个）+ 数据样本 + 模型文件的多重职责 |
| **P1 #11** | config/ 形同虚设 | ⚠️ 部分准确 | ports.json **已删除**，config/ 现在是**完全空目录**（比报告描述的更严重） |
| **P1 #12** | docs/deliverables/artifacts 重叠 | ⚠️ 部分准确 | artifacts/ **已删除**；deliverables/ 已清理为仅剩 README.md；docs/deliverables-migrated/ 存在说明迁移进行中。三者并存已不成立 |

### DDD 架构一致性（5 项）

| 域 | 结论 | 偏差详情 |
| --- | --- | --- |
| dashboard | ✅ 准确 | 确实缺 domain + infrastructure |
| **iam** | ❌ 不准确 | 报告说缺 domain/infrastructure/tests——**现已具备完整四层 + 5 个测试文件**。此域已演进，报告过时 |
| workflow | ✅ 准确 | 确实仅 infrastructure + tests |
| ollama | ⚠️ 部分准确 | 不仅是 infrastructure 缺——整个域是"service-only 模式最小占位"，domain/entities.py 也是占位注释 |
| futures_discount | ⚠️ 部分准确 | "用 interfaces 替代 value_objects"语义有歧义——interfaces.py 是 DDD 接口抽象层，并非 value_objects 替代品 |

### P2 问题（3 项）

| # | 问题 | 结论 |
| --- | --- | --- |
| **P2 #13** | 命名风格不统一 | ✅ 准确 |
| **P2 #14** | store/types 组织不一致 | ✅ 准确 |
| **P2 #15** | 废弃/空目录残留 | ⚠️ 部分准确 — artifacts/、\_backup/ 已清理；logs/ 仍为空目录 |

---

## 📊 准确性分布

| 评级                  | 数量 | 占比 |
| --------------------- | ---- | ---- |
| ✅ 准确               | 8    | 38%  |
| ⚠️ 部分准确（需修正） | 10   | 48%  |
| ❌ 不准确/已过时      | 3    | 14%  |

---

## 🔴 需优先修正的偏差

| 优先级 | 问题                   | 修正内容                                                    |
| ------ | ---------------------- | ----------------------------------------------------------- |
| 🔴 P0  | P0 #4 数据 .db 重复    | 移除 database/data/ 有 .db 的声称；仅 cattle_global.db 同名 |
| 🔴 P0  | P0 #3 api/repositories | "10 文件重复"→"4 文件同名 + 6 文件功能重叠"                 |
| 🟠 P1  | P0 #6 审计文件夹       | 标记为"已修复"或移除                                        |
| 🟠 P1  | P0 #1 easyxt_core      | 从"空壳"列表移除，标记为"有实质代码需评估"                  |
| 🟠 P1  | iam 域                 | 更新为"已具备完整四层+测试"                                 |
| 🟡 P2  | P1 #10/#11/#12         | 更新清理后状态                                              |
| 🟡 P2  | P2 #15                 | 更新 artifacts/\_backup 已清理状态                          |

---

## ✅ 行动清单

| #   | 行动                                             | 紧急度 |
| --- | ------------------------------------------------ | ------ |
| 1   | 修正 P0 #4：database/data/ 无 .db 文件，重写此段 | P0     |
| 2   | 修正 P0 #3：4 个同名文件而非 10 个               | P0     |
| 3   | 移除 P0 #6：3 个审计文件夹已清理                 | P1     |
| 4   | 修正 P0 #1：easyxt_core 非空壳                   | P1     |
| 5   | 更新 iam 域为"完整四层+测试"                     | P1     |
| 6   | 更新 P1 #10/#11/#12 清理后状态                   | P2     |
| 7   | 修正 P0 #5 数量：80+ → 105                       | P2     |

---

## ⚠️ 待完善 / 已知局限

- easyxt_core/ 有实质代码但未被报告捕获——需要额外评估其是否仍在使用
- scripts/ 实际 105 个比报告 80+ 更严重
- use-field-perm.ts vs useFieldPerm.ts 同名重复是真实且突出的问题

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：P0 #1-6 逐项文件系统验证
- Archi（系统架构师）原始产出：DDD 架构一致性 + P1/P2 问题验证
- 主理人（Zhen）补充验证：data/、config/、deliverables/、frontend 目录交叉确认

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
