# 预存权限测试失败修复报告

**日期**：2026-08-28 **工作流**：工作流 1（综合代码审查 · 测试修复专项） **参与成员**：Cody（代码审查师）、Tessa（测试专家）

---

## 📌 TL;DR（执行摘要）

- **结论**：预存的 `fetchAllPermissions` IAM 回退单测失败，**根因在测试 mock 形状写错**，被测实现本身正确，生产无 bug。
- **根因**：`system-manage-permissions.ts` 用 `createApi('/api/v1/iam')`，其 `req()` 经 `parseResponse` **自动解锁 `result.data`**，运行时返回数组本身；测试却把 mock 写成返回包装态 `{ data: [...] }`，导致实现里 `Array.isArray(fallback)` 判 false → 当作空数组 → `result.data` 长度 0。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项 / 🟡中 1 项（测试断言与运行时契约不符）/ 🟢低 0 项
- **阻塞 / 非阻塞**：非阻塞（仅测试失败，不影响运行功能）
- **验证结果**：vitest `system-api.test.ts` 由 102 passed / 1 failed → **104 passed（全绿）**；eslint 0 错；vue-tsc 0 类型错误。

---

## 🎯 核心结论卡片

| 项目       | 内容                                        |
| ---------- | ------------------------------------------- |
| 整体评级   | 🟢 通过（实现无 bug，测试已对齐契约）       |
| 阻塞项数量 | 0                                           |
| 关键行动项 | 2 条（修复 mock + 收口）                    |
| 建议下一步 | 边界用例已补，全测试 104 绿，无需进一步动作 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟡中 | 测试正确性 | system-api.test.ts:996 | `mockClient.req` 返回包装态 `{ data: [...] }`，与 `createApi.req` 运行时解锁行为不符，导致回退分支数据被当空数组 | mock 改为直接返回数组 `[...]` | Cody + Tessa |
| 2 | 🟢低 | 测试覆盖 | system-api.test.ts:1042 | 已增补「Supabase `iam_permissions` 有值时不应回退 IAM」正向边界用例（本次闭环） | 已增补，断言 `not.toHaveBeenCalledWith('/permissions/list')` 固化数据源优先级契约 | Tessa |

## 🏗️ 架构 / 契约影响评估

- **HTTP 封装契约**（Cody 确认）：`src/utils/http/api-base.ts:96` 的 `req` 调用 `parseResponse`（`108–143`），其中 `138–140` 行在响应含 `data` 字段时**返回 `result.data` 本身**。因此 `createApi` 家族的 `req/get/post` 一律解锁；只有 `createRawApi` 家族不解锁。
- **实现正确性**（Cody 确认）：`fetchAllPermissions` 第 108–109 行 `Array.isArray(fallback) ? fallback : []` 防御判断合理，**保持实现不动**；若改为 `fallback?.data` 反而违背 `createApi` 契约（双重解锁）。
- **生产行为**：后端 `GET /api/v1/iam/permissions/list` 返回 `{ success:true, data:[...] }` 时，回退分支能正确返回权限列表，无真实 bug。
- **同文件不变量**（Tessa 确认）：`system-manage-roles` 用 `createRawApi`（不解锁），其 `mockClient.req` 返回 `{ success: true }` 包装态是**正确**的，本次改动严格限定在 permissions 用例，未触碰 `241/247` 等行。

## 🧪 测试覆盖评估

- 修正后：`fetchAllPermissions 在 Supabase 为空时回退到后端 IAM API`（993）3 个断言（调用路径 / 长度 / code）全过。
- 新增：`fetchAllPermissions 在 Supabase iam_permissions 有值时直接返回，不回退 IAM`（1042），断言 `result.data` 长度 1 且 `mockClient.req` **未被调用** `/permissions/list`，固化数据源优先级契约。
- 相邻用例 `fetchAllPermissions 所有数据源为空时返回空数组`（1015，rejected 路径）相互独立，不受影响。
- 全文件回归：`104 passed / 104`（此前 102 passed / 1 failed → 103 → 104）。
- eslint：`system-api.test.ts` 0 错；vue-tsc 0 类型错误。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修正 `fetchAllPermissions` IAM 回退用例的 mock 形状（`{ data:[...] }` → `[...]`） | Tessa | P0 | 已完成 |
| 2 | 提交测试修复，使 develop 全测试套件绿 | 主理人 | P0 | 本次 |
| 3 | 增补「Supabase `iam_permissions` 有值时跳过 IAM 回退」边界用例，固化数据源优先级契约 | Tessa | P2 | 已完成（1042 行） |

---

## ⚠️ 待完善 / 已知局限

- ✅ 已闭环：Tessa 建议的「Supabase 有值不回退」正向边界用例（P2）现已增补（1042 行），`system-api.test.ts` 由 103 → 104 passed。
- 本次仅修复前端单测，未触碰后端；后端 `/api/v1/iam/permissions/list` 行为此前已确认符合 `{ data: [...] }` 契约。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：实现层审查结论——`createApi.req` 经 `parseResponse` 解锁（api-base.ts:96/138-140）；实现 `Array.isArray` 守卫合理，根因仅在测试 mock，不应改实现。
- Tessa（测试专家）原始产出：测试修正方案确认——mock 改返回数组后 3 断言全过、rejected 用例不受影响；建议补正向边界用例；提醒勿误改 `createRawApi` 用例。
- 实测验证：`npx vitest run system-api.test.ts` → 103 passed；`npx eslint system-api.test.ts` → 0 错。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
