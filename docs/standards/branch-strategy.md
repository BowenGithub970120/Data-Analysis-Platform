# GitHub Flow 分支策略

## 分支模型

本项目采用简化的 **GitHub Flow**，适合小团队/个人迭代：

```
master (受保护)          ← 稳定发布线，仅通过 PR 合入
  │
  ├── develop            ← 日常开发集成分支
  │     │
  │     ├── feat/xxx     ← 功能分支（从 develop 拉出，合并回 develop）
  │     ├── fix/xxx      ← 缺陷修复分支
  │     └── refactor/xxx ← 重构分支
  │
  └── hotfix/xxx         ← 紧急修复（从 master 拉出，合并回 master + develop）
```

## 分支命名规范

| 类型  | 格式              | 示例                        |
| ----- | ----------------- | --------------------------- |
| 功能  | `feat/<简述>`     | `feat/quant-pipeline`       |
| 缺陷  | `fix/<简述>`      | `fix/auth-redirect-loop`    |
| 重构  | `refactor/<简述>` | `refactor/router-registry`  |
| 文档  | `docs/<简述>`     | `docs/deployment-guide`     |
| 热修  | `hotfix/<简述>`   | `hotfix/db-connection-leak` |
| CI/CD | `ci/<简述>`       | `ci/deploy-workflow`        |

## 日常开发流程

1. 从 `develop` 拉最新：`git checkout develop && git pull`
2. 创建功能分支：`git checkout -b feat/my-feature`
3. 开发 + 提交（遵循 commitlint 规范）
4. 推送并创建 PR 到 `develop`
5. CI 通过后自审/审查，合入 `develop`
6. 定期从 `develop` 合入 `master`（发布时）

## 发布流程

1. `develop` 测试通过后，创建 PR：`develop` → `master`
2. 合入 `master` 后打 tag：`git tag -a v0.2.0 -m "v0.2.0: 简述"`
3. 推送 tag：`git push origin v0.2.0`
4. CD 流水线自动触发部署

## 热修流程

1. 从 `master` 拉分支：`git checkout -b hotfix/critical-bug master`
2. 修复 + 测试
3. PR 合入 `master`（打 tag）+ 同步合入 `develop`

## master 分支保护（GitHub 设置）

当仓库推送到 GitHub 后，在 Settings → Branches 中配置：

- ✅ Require pull request before merging（至少 1 个审批）
- ✅ Require status checks to pass（CI 必须通过）
- ✅ Require conversation resolution before merging
- ✅ Do not allow force pushes
- ✅ Do not allow deletions

## Tag 版本规范

遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)：

- `vMAJOR.MINOR.PATCH`
- MAJOR：不兼容的 API 变更
- MINOR：向下兼容的功能新增
- PATCH：向下兼容的缺陷修复

当前版本：**v0.1.0**（初始稳定版本）
