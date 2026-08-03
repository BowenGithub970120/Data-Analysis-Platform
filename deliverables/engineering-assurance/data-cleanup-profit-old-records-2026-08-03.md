# 利润分析旧记录清理 & 审查发现 F1–F5 状态收口

**日期**：2026-08-03
**工作流**：数据清理 + 审查收尾（非标准 5 工作流；延续 `code-review-profit-cascade-fix-2026-08-03.md`）
**参与成员**：impl-cascade-fix（实现）、code-reviewer（科迪，复审）、主理人（甄宇航，编排）

---

## 📌 TL;DR（执行摘要）

- **F2 旧记录清空**：用户拍板"旧记录清空吧，已不适配"。已按铁律**先备份、再删除**——`profit_business` 表 36 行旧格式业务记录（不含 `productName` key）全部清除，活跃表 `business_records`（0 行）未误伤。
- **代码现状更正**：复核源码发现，上一轮复审提的 F1/F3/F5 **实际已在实现中落地**，无需再修；仅 F4 为可选规范收尾。
- **严重度分布**：🔴0 / 🟠0 / 🟡0（本次无新增阻塞）/ 收尾项 F4 为 🟢
- 阻塞 / 非阻塞：非阻塞，可合入

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过（收尾完成） |
| 阻塞项数量 | 0 |
| 关键行动项 | 1 条（F4 可选） |
| 建议下一步 | 可 git 提交；F4 视规范统一需求决定 |

---

## 一、F2 旧记录清空（已执行）

### 定位结论（Explore 调查）
- 利润分析销售记录持久化于后端 SQLite：`C:\Users\Scarcity\Desktop\Data-analysis\data\app\profit_analysis.db`
- **活跃表 `business_records`**：当前 0 行，新数据写入此表（DDD `SQLiteBusinessRecordRepository`）
- **旧格式表 `profit_business`**：36 行，全部不含 `productName` key（旧 3 级格式），由旧 `ProfitRepository` 写入，**且被 backtest 模块 `ProfitService` 共用**
- 两表均为独立表，无外键依赖，清空不破坏其他业务表
- 前端无 localStorage/IndexedDB 缓存，清库即清干净

### 执行（遵守"先备份再删"铁律）
1. **备份**：`profit_analysis.db` → `profit_analysis.db.bak_20260803`（77824 字节，与原库一致，备份成功）
2. **删除**：`DELETE FROM profit_business WHERE business_data NOT LIKE '%productName%'`
3. **验证**：删除 36 行，删除后 `profit_business` = 0 行；`business_records` = 0 行（无新格式数据误删）

### ⚠️ 已知副作用
`profit_business` 同时是 backtest 模块 `ProfitService` 的存储。清空的 36 行中含 backtest 历史利润结果。如需恢复，用备份整体库还原即可：
```
cp "C:/Users/Scarcity/Desktop/Data-analysis/data/app/profit_analysis.db.bak_20260803" \
   "C:/Users/Scarcity/Desktop/Data-analysis/data/app/profit_analysis.db"
```

---

## 二、F1–F5 代码状态（读源码确认，非凭汇报）

| 项 | 复审建议 | 实际代码状态 | 证据（文件:行） | 还需改？ |
|----|---------|-------------|----------------|---------|
| F1 | 缓存返回前防御性拷贝 | ✅ 已落地 | `market_price_service.py:455` `{k: list(v) for k, v in fixed.items()}` | 否 |
| F3 | TTL 可配置化 + 手动失效 | ✅ 已落地 | `:411-421` `_FIXED_DISTINCT_TTL = int(os.environ.get("MARKET_FIXED_DISTINCT_TTL","300"))` + `invalidate_fixed_distinct_cache()` | 否 |
| F5 | 移除未用 `watch` import | ✅ 已落地 | `SalesSection.vue:295` `import { ref, computed } from 'vue'`（无 watch） | 否 |
| F4 | sentinel 参数化 | 🟢 部分落地 | 哨兵已抽常量 `_FACTORY_CODE_SENTINEL`（:414），但 `!= ''` / `!= '-'` 仍 f-string 硬编码拼入（:526 / :531） | 可选（见下） |

> **说明**：F1/F3/F5 在上一轮实现工程师修复 #1–#5 时已顺带完成（修复缓存/TTL/重构 handler 时一并处理），科迪复审时按"初始未修"提为建议，但代码现已满足。

---

## 三、F4 处理建议（🟢 可选）

**现状**：`exclude_sentinel`（`_FACTORY_CODE_SENTINEL = "-"`）是硬编码常量，`!= ''` / `!= '-'` 以 f-string 拼入 SQL。值非用户输入，**无注入风险**；列名均硬编码、用户值均经 `build_multi_value_condition` 参数化、JOIN 分支另有 `validate_where_clause` 校验。

**与规范的唯一不一致**：本模块约定"过滤值一律参数化（`?`）"，哨兵/空串却直接拼字面量。属纯规范一致性问题，无功能/安全影响。

**主理人建议**：**可修可不修**。若追求代码规范彻底统一，约 2 行改动即可（join 分支 `AND {col} != ?` + `params.append(sentinel)`；无参分支 `!= ''` 同理）——但无参分支无 params 列表，需微调构造。鉴于当前实现已安全正确，**推荐留作技术债，不主动改**，除非后续你要求全模块 SQL 拼接风格统一。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | F2：清空 `profit_business` 旧格式记录（已执行，已备份） | impl-cascade-fix | ✅ 完成 | 2026-08-03 |
| 2 | F4：哨兵/空串参数化（可选，规范统一） | 待定 | P3 | 视规范需求 |
| 3 | 整体 git 提交（业务记录清理 + 级联改造 + 审查发现修复） | 用户/主理人 | P2 | 待用户确认 |

---

## ⚠️ 待完善 / 已知局限

- backtest 模块历史利润结果随 `profit_business` 清空一并删除（已备份可恢复）
- `profit_drafts`（旧版草稿表，3 行）、`profit_records`（0 行孤儿表）未动，属遗留；如需可后续一并清理
- F4 保持硬编码拼接（安全但非全参数化风格）

---

## 📚 数据来源 & 成员产出索引

- Explore 调查原始产出：利润分析销售记录持久化定位报告（存储路径 / 表结构 / 旧记录识别 SQL / 备份方式）
- 科迪（code-reviewer）原始产出：`code-review-profit-cascade-fix-2026-08-03.md`（复审 F1–F5 建议）
- 实现工程师 impl-cascade-fix 原始产出：#1–#5 修复（含 F1/F3/F5 顺带落地）
- 备份文件：`data/app/profit_analysis.db.bak_20260803`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
