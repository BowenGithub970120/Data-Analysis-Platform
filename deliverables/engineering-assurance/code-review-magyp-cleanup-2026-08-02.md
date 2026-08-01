# MAGyP 治理收尾清理报告

**日期**：2026-08-02 **工作流**：工作流 5 技术债评估（ADR-002 治理收尾） **参与成员**：Cody（代码审查师）、Tessa（测试专家）、主理人（文件操作）

---

## 📌 TL;DR（执行摘要）

- 整体结论：三项 ADR-002 治理收尾清理全部落地并实跑验证——① 备份库已从项目彻底移除（防误还原）；② scheduler 测试已 quarantine（默认 `pytest backend/tests` 收集不再 `Interrupted`）；③ 冻结测试已建独立 CI stage（强制独立运行，避免被收集错误掩盖）。
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 1 项 / 🟢低 0 项
- 阻塞 / 非阻塞：非阻塞。所有动作已完成验证；仅 CI 硬门禁依赖「主库是否随 CI 可用」的决策（用户拍板）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 3 条已完成 + 2 条待用户决策 |
| 建议下一步 | 决策是否 git 提交工作区改动；决策是否 cache/入库 `cattle_argentina.db` 让 CI stage 成为硬门禁 |

---

## 🧹 清理动作结果

### 一、备份库移除（防误还原）

- **动作**：将 `data/cattle_global/backup_pre_revert_20260730/`（1.2G，含 7 个 .db：argentina/brazil/canada/mla/paraguay/uruguay/usa）从项目移至桌面后直接删除（回收站 API 被环境安全策略阻止，按用户明确指令直接删除，不可通过回收站恢复）。
- **验证**：项目内已无该目录；该备份含 ADR-002 治理前 2026 污染快照，现已彻底消失，杜绝「误还原重新引入污染」的风险。
- **来源**：主理人执行。

### 二、scheduler 测试 Quarantine（Cody）

- **文件**：`backend/tests/test_src_apps_boost.py`
- **改动**：
  - 顶层 import（`src.apps.scheduler.domain.entities` / `infrastructure.repositories`）用 `try/except ImportError` 包裹（:90–107），缺失时符号置 `None`；
  - 6 个 scheduler 测试类加 `@pytest.mark.skip(reason="src.apps.scheduler removed; quarantined pending decision")`：TestTaskStatus(:815) / TestLogStatus(:824) / TestScheduledTask(:832) / TestTaskLog(:879) / TestSQLiteTaskRepository(:924) / TestInMemoryTaskLogRepository(:1014)；
  - 保留 `QUARANTINE` / `TODO` 注释，待 ADR-002 决策后恢复模块或删除本文件。
- **验证**：单文件 `163 passed, 18 skipped`（exit 0）；全仓 `--co` `6976 tests collected`，无 `Interrupted` / 任何 collection error。
- **来源**：Cody（先确认 `src.apps.scheduler` 包确已废弃/移除：backend/src/apps/ 下无 scheduler 子目录）。

### 三、冻结测试独立 CI stage（Tessa）

- **文件**：`.github/workflows/ci.yml`（新增 `magyp-frozen` job，未新建文件、未改 pyproject）。
- **改动**：独立 job，`env: CATTLE_ARGENTINA_DB: ${{ github.workspace }}/data/cattle_global/cattle_argentina.db`，运行 `python -m pytest backend/tests/test_magyp_comparison_frozen.py -o addopts="" -v`；继承 `on`（push main/develop、PR main），与 backend/frontend 并行。
- **验证**：本地 `1 passed`（两对比表 MAX(period)=2025-12 且无 >=2026-01 行）。
- **缺口（🟡中）**：主库 `data/cattle_global/cattle_argentina.db` 在 `.gitignore`（~65MB），CI 默认无该 DB → 此 stage 会 `pytest.skip`（仅提供隔离信号，非硬断言）。已在 ci.yml 注释给出 `actions/cache`（key: magyp-frozen-db-v1）或 Release Artifact 下载两种就绪方案。
- **来源**：Tessa。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 备份库已从项目移除并删除（防误还原，1.2G 治理前快照） | 主理人 | 已完成 | 2026-08-02 |
| 2 | scheduler 测试 quarantine，消除默认收集 `Interrupted` | Cody | 已完成 | 2026-08-02 |
| 3 | 冻结测试独立 CI stage（`magyp-frozen` job） | Tessa | 已完成 | 2026-08-02 |
| 4 | 决策是否 git 提交工作区改动（ci.yml、test_src_apps_boost.py） | 用户 | P2 | 待定 |
| 5 | 决策是否 cache/入库 `cattle_argentina.db` 让 CI stage 成为硬门禁 | 用户 | P1 | 待定 |

---

## ⚠️ 待完善 / 已知局限

- 主库在 `.gitignore`，CI 默认无 DB，`magyp-frozen` job 目前为**软 skip**（仅隔离信号，非硬断言）。需恢复 DB（cache/artifact）后才对冻结不变式做硬校验。
- 工作区改动（ci.yml、test_src_apps_boost.py）**尚未 git 提交**。
- 备份已删除（含桌面副本清理），若需恢复 ADR-002 治理前快照已不可得——此不可逆性已获用户明确授权。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：quarantine 报告——`test_src_apps_boost.py` import 隔离 + 6 类 skip，实测 `163 passed / 18 skipped`、全仓 `6976 collected` 无 error。
- Tessa（测试专家）原始产出：CI stage 报告——`ci.yml` 新增 `magyp-frozen` job，本地 `1 passed`，指出主库 gitignore 导致 CI 软 skip 缺口。
- 主理人产出：备份库移动 + 删除（1.2G，已确认项目内移除）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
