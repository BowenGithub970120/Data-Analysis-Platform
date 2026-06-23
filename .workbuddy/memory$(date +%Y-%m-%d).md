
## 递归更新错误修复（2026-05-02）
- **问题**：`useStrategyParams.ts` 中的 deep watcher 在回调中修改 `param.options` 导致无限递归，`Maximum recursive updates exceeded`
- **根因**：`watch(options.getParams(), ..., { deep: true })` 回调内直接修改被观察对象，即使有 `_pauseSync` 标志也无法阻止 Vue 3 的响应式调度器重新触发
- **修复**：彻底移除 deep watcher，改用：
  - `watch(() => options.getParams().length, ...)` 只监听数组长度变化
  - 新增 `syncOptionsFromText()` 和 `onOptionsTextChange(index)` 受控同步方法
  - `StrategyParamsBuilder.vue` 改用 `:model-value` + `@update:model-value` 替代直接 `v-model` 到数组元素
- **文件变更**：
  - `src/views/quant-analysis/strategy/composables/useStrategyParams.ts` - 彻底重写
  - `src/views/quant-analysis/strategy/components/StrategyParamsBuilder.vue` - 修改 textarea 绑定方式
- **引擎策略不显示**：很可能是递归错误导致组件崩溃，修复根因后应能正常显示（需确保后端运行）

## TypeScript 错误（待处理）
- `src/components/core/layouts/art-global-search/index.vue` - 路由类型错误（非本次修改引起）
- `src/api/quant/backtrader.ts` - 类型约束错误（非本次修改引起）
