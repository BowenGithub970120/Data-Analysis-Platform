# 因子编辑器 — 交付概览

## TL;DR
仿照策略研究 Monaco 编辑器，为因子分析平台实现了完整的因子编辑器（86 算子 DSL 语法高亮 + 自动补全 + 悬浮文档 + 公式验证 + CRUD）。

## 交付概览

| 项目 | 状态 |
|------|------|
| vue-tsc | ✅ 0 errors |
| vite build | ✅ 成功 |
| 后端 import | ✅ 全部通过 |
| API 端点 | ✅ 6 个新端点 |
| Monaco 语言 | ✅ factor DSL（自定义 Monarch） |
| 自动补全 | ✅ 86 算子 + 列名 + 常量 |
| 悬浮文档 | ✅ 算子签名 + 中文描述 |

## 新建文件（3）

| 文件 | 行数 | 说明 |
|------|------|------|
| `factor/constants/factor-language.ts` | ~756 | 86 算子元数据 |
| `factor/composables/useFactorEditor.ts` | ~250 | Monaco composable |
| `factor/components/FactorEditorPanel.vue` | ~230 | 编辑器主组件 |

## 修改文件（6）

| 文件 | 变更 |
|------|------|
| `factor/constants/factor-ui.ts` | +editor tab |
| `factor/index.vue` | +FactorEditorPanel 导入和渲染 |
| `api/quant/factor.ts` | +6 API 方法 + FactorDefinitionItem 类型 |
| `backend/models/factor.py` | +FactorDefinitionRequest + TestFormulaRequest |
| `backend/routers/quant/factor_router.py` | +6 端点 |
| `backend/services/factor_service.py` | +6 方法（get_operators/test_formula/CRUD） |

## 新后端端点

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/v1/factor/operators` | 算子注册表元数据 |
| POST | `/api/v1/factor/test-formula` | AST 校验 + 演示数据评估 |
| POST | `/api/v1/factor/definitions` | 创建/更新因子定义 |
| GET | `/api/v1/factor/definitions` | 列出用户因子 |
| GET | `/api/v1/factor/definitions/{id}` | 获取单个因子 |
| POST | `/api/v1/factor/definitions/{id}/delete` | 删除因子 |

## 用户下一步

1. `npm run dev` 启动前端，访问 `/quant-analysis/factor` 查看「因子编辑器」Tab
2. 在编辑器中输入因子公式（如 `(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)`），Ctrl+Space 触发自动补全
3. 点击「验证并测试」按钮测试公式
4. 点击「保存因子」保存到数据库
5. 后端需确保 `factor_definitions` 表已创建（Alembic 迁移）
