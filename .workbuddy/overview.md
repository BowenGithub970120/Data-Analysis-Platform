# Phase 3 — ML 节点移植 + VueFlow 画布升级 完成总结

## TL;DR
工作流系统全面升级：画布从 div+SVG → @vue-flow/core 真实拖拽，节点从 16 → 31（+15 ML/适配节点）

## 交付概览

| 阶段 | 内容 | 文件数 | 状态 |
|------|------|--------|------|
| Phase 3a | @vue-flow/core 画布升级 | 3 | ✅ |
| Phase 3b | ML 节点移植（9个模型+6个适配） | 15 | ✅ |

**验证**: 31节点注册 ✅ / ruff 0错误 ✅ / vue-tsc 零新增 ✅ / lightgbm 4.6.0 安装 ✅

## 新增节点（15个）

### ML 模型节点（9个，group: 07-ML模型）
| 节点 | 类名 | 依赖 | 行数 |
|------|------|------|------|
| XGBoost回归预测 | XGBoostRegControl | xgboost+sklearn | 173 |
| 随机森林回归 | RandomForestControl | sklearn | 161 |
| SVM回归预测 | SVMControl | sklearn | 212 |
| PCA因子降维 | PCAFactorControl | sklearn | 360 |
| LightGBM回归预测 | LightGBMControl | lightgbm | 152 |
| ML-XGBoost预测 | MLXgboostControl | xgboost+sklearn | 173 |
| ML因子构建 | MLFactorBuildControl | 多模型 | 164 |
| ML多因子构建 | MLMultiFactorBuildControl | 多模型 | 236 |
| Spearman因子构建 | SpearmanFactorControl | 多模型 | 164 |

### 适配节点（6个）
| 节点 | 类名 | 行数 |
|------|------|------|
| 因子权重计算 | FactorWeightCalcControl | 99 |
| 因子构建Pro | FactorBuildProControl | 156 |
| 特征工程构建 | FeatureEngineeringBuildNode | 94 |
| 期货回测 | FutureBacktestControl | 170 |
| 因子分析图表 | FactorAnalysisChartControl | 130 |
| 因子相关性图表 | FactorCorrelationChartControl | 102 |

## VueFlow 画布升级

- @vue-flow/core ^1.48.2 + background/controls/minimap
- workflow/index.vue 重写（591→510行）
- Store 添加 flowNodes/flowEdges/nodeTypes
- 拖拽建节点 + 连线 + 缩放 + 小地图 + 保存/加载

## 未移植（需 torch/tensorflow）
- GRUControl, LSTMControl, MTLNNControl, MTLFactorBuildControl

## Phase 3 剩余
- AI Pipeline 集成
- 4个深度学习节点（待安装 torch/tensorflow）
