## 变更说明

<!-- 2~5 句话说明变更的目的和主要改动 -->

## 变更类型

- [ ] feat（新功能）
- [ ] fix（Bug 修复）
- [ ] refactor（重构）
- [ ] perf（性能优化）
- [ ] test（测试补充）
- [ ] docs（文档更新）
- [ ] chore（配置/工具链）
- [ ] security（安全修复）

## 影响范围

<!-- 列出受影响的模块/页面/API，如： -->
<!-- - backend/routers/beef/wechat.py -->
<!-- - src/views/system/beef-console/WechatPanel.vue -->

## 🔴 安全影响评估（必填）

> 详见 `docs/CODE_REVIEW_STANDARDS.md` 第 2 节

- [ ] 此 PR **不涉及**安全相关变更
- [ ] 此 PR **涉及**安全相关变更（请逐项说明）：

<!-- 如涉及安全变更，请填写以下内容 -->
- **新增公开端点**：是 / 否。如是，列出路径和公开原因：
- **修改认证/授权逻辑**：是 / 否
- **修改文件上传/下载**：是 / 否
- **新增外部依赖**：是 / 否。如是，列出包名和用途：

## 自查清单

- [ ] 本地 `pnpm dev` 启动验证通过
- [ ] `vue-tsc` 0 errors / `ruff` 0 errors
- [ ] `pnpm lint` / `ruff format --check` 通过
- [ ] 单文件不超过 500 行（超标需说明理由）
- [ ] 新增业务逻辑有对应测试
- [ ] 前后端 API 字段名一致（手动 diff 确认）
- [ ] API 路径精确匹配后端路由前缀（不依赖 Vite proxy 兜底 rewrite）
- [ ] 无硬编码密钥 / 密码 / Token
- [ ] 无新增 `any` 类型（至少用 `unknown`）
- [ ] 安全检查脚本通过（`python scripts/pr_review.py --security-only`）
- [ ] 环境变量变更同步到 `.env.example`（不暴露真实值）

## 测试

- [ ] 本地启动验证通过
- [ ] 新增 / 修改了以下测试：
<!-- - test_xxx_yyy: 测试边界条件... -->

## 关联 Issue

<!-- Closes #xxx / Relates to #xxx -->
