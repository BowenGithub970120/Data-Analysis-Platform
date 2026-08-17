# ADR-003 — pre-commit 钩子假阳性：架构检查历史债 + 覆盖率阈值按全仓计

> **⚠️ 修订（2026-08-17）**：经复核，本文初版"两个假阳性会拦截提交"的结论**不成立**。
>
> - 实际生效的 pre-commit hook 是 `.husky/pre-commit`（`git config core.hooksPath = .husky/_`），只跑 **lint-staged（eslint+prettier+stylelint）+ ruff**，**不含** architecture-check 和 pytest。
> - `.pre-commit-config.yaml` 与 `.git/hooks/pre-commit` 是**僵尸配置**（被 core.hooksPath 绕过，从未在提交时执行）。
> - 问题重新定性：
>   - `--cov-fail-under=50` 只影响**本地 pytest**（跑少量文件时 fail），CI 已有独立覆盖率门禁 `.github/workflows/ci-coverage-gate.yml`（用 `-o addopts=""` 覆盖，阈值 60%）。✅ **已修复**：从 `backend/pyproject.toml` addopts 删除该参数。
>   - architecture-check 的 11 errors 是真实历史 DDD 债（含部分模块未声明 `__architecture_pattern__`），但它不拦截提交，属独立技术债项，**未清**。

**日期**: 2026-08-09 | **状态**: 已诊断，待团队决策 | **作者**: 齐活林

## 摘要

本仓 pre-commit 钩子（`.pre-commit-config.yaml` + `.git/hooks/pre-commit`）有**两个假阳性门**，导致对“增量提交某个 .py 文件”这类操作实际不可用：

1. `architecture-check`：扫描全仓报 11 个 DDD 分层缺失错误——均为历史遗留，perpetually fail。
2. `pytest` 映射脚本：覆盖率阈值 (`--cov-fail-under=50`) 按**全仓 source** 计，部分提交永远达不到 → 卡提交。

下面逐一诊断并给修复建议。

---

## 问题 1：architecture-check — 全仓历史 DDD 债导致永远 FAIL

### 症状

```
python scripts/architecture_check.py --all
→ 检查完成: 20 个模块
    [FAIL] 错误: 11
    [WARN] 警告: 35
```

### 根因

`architecture_check.py --all` 遍历 `backend/src/apps/*` 下所有模块，按 DDD 规范检查：

- 是否具备 `domain/`、`application/`、`api/` 目录；
- `infrastructure/repositories.py` 是否存在；
- 依赖方向是否正确。

多个模块因缺失上述目录而失败。这些失败**与用户本次提交的 .py 文件无关**，但因钩子配置了 `always_run: true` + `pass_filenames: false`，每次提交都跑全量，每次都被历史债卡住。

### 修复建议（二选一）

| 方案 | 做法 | 优点 | 缺点 |
| --- | --- | --- | --- |
| **A. 清理历史债** | 补齐所有 11 个错报模块的 DDD 目录 | 根除问题，钩子恢复有效 | 工作量大，可能涉及大量空壳目录/文件 |
| **B. 降低门控等级** | 在 `architecture_check.py` 中加 `--warn-only` 模式，pre-commit hook 用该模式→只警告不拦截 | 改动极小（一行参数 + hook entry 改） | 架构监控降级，只在 CI 做实拦截 |

**推荐 B（短期）**：加 `--warn-only` 不改变检查逻辑，只在 pre-commit 环节告警（STDERR 仍打印供查看），保留 CI 全量跑时严格 Fail。实施步骤：

1. 在 `architecture_check.py` 加 `--warn-only` flag（有错也 exit 0）。
2. `.pre-commit-config.yaml` 中 `architecture-check` 的 entry 改为 `python scripts/architecture_check.py --all --warn-only`。
3. CI pipeline 保持 `--all`（no --warn-only），保证合并门不降。

---

## 问题 2：pytest coverage — fail_under=50 按全仓 source 计

### 症状

提交单个 `crawlers/beeftochina/tests/` 下 .py：

- 映射脚本 (`backend/scripts/precommit_test_mapper.py`) 循规则映射出 `backend/tests/test_crawler_*.py`（3 文件）；
- `backend/pyproject.toml` 的 `addopts` 注入 `--cov=backend --cov-fail-under=50`；
- 3 个测试文件覆盖仅约 4.44% 全仓 → **FAIL Required test coverage of 50% not reached** → pytest 退出码 1 → 钩子拦截。

测试本身 **46 passed**，无代码缺陷。

### 根因

覆盖率阈值 (`--cov-fail-under=50`) 直接写入了 `backend/pyproject.toml` 的 `addopts`（`backend/pyproject.toml:10`），任何一次 `pytest` 调用都会继承。而映射脚本按 staged 文件做最小化测试集，与“全仓 50%”天然矛盾。

### 修复建议（三选一）

| 方案 | 做法 | 优点 | 缺点 |
| --- | --- | --- | --- |
| **A. 从 addopts 移除 `--cov-fail-under`** | 把 `fail_under` 放进 `[tool.coverage.report]`，仅在 `--cov-report` 时生效 | 简单改一行，不影响 CI（CI 通常显式传 `--cov`） | CI 需确认 `--cov-report` 正确触发 fail_under |
| **B. pre-commit 映射脚本中加 `--no-cov`** | 在 `precommit_test_mapper.py` 的命令行加上 `--no-cov`（或 `--override-ini="addopts="`） | 精准：pre-commit 不跑覆盖率 | 改映射脚本；且无法 catch 覆盖下降（本来也不该在 hook 里做） |
| **C. 在 CI 里单独设 fail_under** | `addopts` 保持 `--cov --cov-report=...` 但删 `--cov-fail-under`；CI 命令显式加 `--cov-fail-under=50` | 最干净：hook 跑测试不卡覆盖率，CI 卡 | CI 配置需同步改 |

**推荐 A（最轻量）**：把门控从 `addopts` 迁到 `[tool.coverage.report]`。具体：

- 删 `backend/pyproject.toml:10` 中的 `--cov-fail-under=50`。
- 在 `[tool.coverage.report]` 下加 `fail_under = 50`。
- 效果：`pytest --cov-report=term`（CI 用）时会因 `fail_under=50` 失败；pre-commit 映射脚本无 `--cov-report` → 不触发 fail_under。

```diff
# backend/pyproject.toml
- addopts = "-v --tb=short --cov=backend --cov-report=term --cov-report=html --cov-report=json --cov-fail-under=50"
+ addopts = "-v --tb=short --cov=backend --cov-report=term --cov-report=html --cov-report=json"

[工具.tool.coverage.report]
  exclude_lines = [...]
+ fail_under = 50
```

---

## 决策等待

两个问题均需团队确认方案后再实施。优先级：

| 问题 | 紧迫度 | 理由 |
| --- | --- | --- |
| 问题 2（覆盖率阈值） | **高** | 任何 `.py` 增量提交（crawler / insight / service 等）全都会被拦截。 |
| 问题 1（DDD 历史债） | **中** | 如问题 2 修复但 1 未修，仍会因 `architecture-check` always_run 拦截；但修了 1 的 B 方案后即可全量恢复钩子。 |

**建议顺序**：先修问题 2 的推荐方案 A（5 分钟改一行 + CI 验证），再确定问题 1 走 A 还是 B。两个修完，pre-commit 钩子即可对日常提交真正可用。
