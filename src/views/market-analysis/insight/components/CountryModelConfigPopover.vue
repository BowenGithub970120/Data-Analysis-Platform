<script setup lang="ts">
  // 审计#9批次3: 类型错误已修复
  /**
   * CountryModelConfigPopover — 单国模型配置弹出面板
   *
   * 在设置面板中展示单国的完整模型配置，包括：
   * - model_mode（模型策略）
   * - optimize（参数最优化开关）
   * - enabled_models（可选模型多选）
   * - model_params（手动参数表单）
   *
   * 通过 click-to-open 按需渲染，不产生巨石组件。
   */
  import { computed, ref, watch } from 'vue'
  import { useMarketInsightStore, useMarketInsightModelStore } from '@/store/modules/market-insight'

  const props = defineProps<{
    countryKey: string
    countryLabel: string
  }>()

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  const visible = ref(false)

  // ── 当前国家的配置 ──
  const config = computed(() => store.countryModels[props.countryKey] || {})
  const modelMode = computed({
    get: () => config.value.model_mode || 'auto',
    set: (v: string) => {
      store.countryModels = {
        ...store.countryModels,
        [props.countryKey]: { ...config.value, model_mode: v }
      }
    }
  })
  const optimize = computed({
    get: () => !!config.value.optimize,
    set: (v: boolean) => {
      store.countryModels = {
        ...store.countryModels,
        [props.countryKey]: { ...config.value, optimize: v }
      }
    }
  })

  // ── 启用模型（多选芯片） ──
  const _allModelOptions = computed(() => {
    return modelStore.models.map((m) => ({ value: m.key, label: m.label }))
  })
  const enabledModels = computed({
    get: () => config.value.enabled_models || [],
    set: (v: string[]) => {
      store.countryModels = {
        ...store.countryModels,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        [props.countryKey]: { ...config.value, enabled_models: v.length > 0 ? v : undefined } as any
      }
    }
  })

  // 简化展示：只显示前 5 个已选 + "+N 更多"
  const shownModels = computed(() => enabledModels.value.slice(0, 5))
  const hiddenCount = computed(() => Math.max(0, enabledModels.value.length - 5))
  const hasModelOverrides = computed(
    () => config.value.enabled_models !== undefined && config.value.enabled_models !== null
  )

  // ── 模型参数 ──
  const currentSchema = computed(() => modelStore.currentSchema?.schema)
  const schemaGroups = computed(() => currentSchema.value?.groups || [])
  const hasSchemaParams = computed(
    () => schemaGroups.value.length > 0 && schemaGroups.value.some((g) => g.fields.length > 0)
  )

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const localParams = ref<Record<string, any>>({})
  watch(
    () => config.value.model_params,
    (v) => {
      localParams.value = v ? { ...v } : {}
    },
    { immediate: true }
  )

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function updateParam(key: string, val: any) {
    localParams.value = { ...localParams.value, [key]: val }
    store.countryModels = {
      ...store.countryModels,
      [props.countryKey]: { ...config.value, model_params: { ...localParams.value } }
    }
  }

  function resetToGlobal() {
    const cleaned = { ...config.value }
    delete cleaned.model_params
    delete cleaned.enabled_models
    delete cleaned.optimize
    store.countryModels = { ...store.countryModels, [props.countryKey]: cleaned }
    localParams.value = {}
  }

  const hasOverrides = computed(
    () => hasModelOverrides.value || !!config.value.model_params || !!config.value.optimize
  )

  // 配置摘要文本（显示在主列表的 badge 中）
  const configSummary = computed(() => {
    const parts: string[] = []
    if (hasModelOverrides.value) parts.push(`${enabledModels.value.length}模型`)
    if (config.value.optimize) parts.push('最优')
    if (config.value.model_params && Object.keys(config.value.model_params).length > 0)
      parts.push('调参')
    return parts.join('·')
  })
</script>

<template>
  <span class="country-config-trigger" @click.stop="visible = !visible">
    <span v-if="hasOverrides" class="config-badge" :title="configSummary">
      {{ configSummary }}
    </span>
    <span v-else class="config-hint">
      <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
        <circle cx="7" cy="7" r="6" stroke="currentColor" stroke-width="1" />
        <path
          d="M7 4.5V4.51M7 6.5V10"
          stroke="currentColor"
          stroke-width="1.2"
          stroke-linecap="round"
        />
      </svg>
    </span>
  </span>

  <Transition name="el-zoom-in-top">
    <div v-if="visible" class="country-config-overlay" @click.self="visible = false">
      <div class="country-config-panel">
        <!-- 头部 -->
        <div class="panel-header">
          <span class="panel-title">{{ countryLabel }} · 模型配置</span>
          <button class="panel-close" @click="visible = false">
            <svg width="16" height="16" viewBox="0 0 16 16">
              <path
                d="M4 4l8 8M12 4l-8 8"
                stroke="currentColor"
                stroke-width="1.5"
                stroke-linecap="round"
              />
            </svg>
          </button>
        </div>

        <!-- 模型策略 -->
        <div class="config-section">
          <label class="section-label">模型策略</label>
          <el-select v-model="modelMode" size="small" style="width: 120px">
            <el-option label="自动" value="auto" />
            <el-option label="推荐" value="recommended" />
            <el-option label="轻量" value="lightweight" />
          </el-select>
        </div>

        <!-- 参数最优化 -->
        <div class="config-section">
          <div class="section-row">
            <label class="section-label">参数最优化</label>
            <el-switch v-model="optimize" size="small" />
          </div>
          <p class="section-desc">
            开启后忽略手动参数，使用网格搜索自动找最优 (p,d,q)(P,D,Q) 组合。 预计耗时 10-30s/国。
          </p>
        </div>

        <!-- 启用模型 -->
        <div class="config-section">
          <label class="section-label">启用模型</label>
          <div class="model-chips">
            <el-checkbox-group v-model="enabledModels" size="small">
              <el-checkbox-button
                v-for="m in shownModels"
                :key="m"
                :label="m"
                :value="m"
                size="small"
              />
            </el-checkbox-group>
            <span v-if="hiddenCount > 0" class="chip-more">+{{ hiddenCount }} 更多</span>
          </div>
          <p class="section-desc">
            {{ enabledModels.length > 0 ? `已选 ${enabledModels.length} 个` : '全部模型' }}
          </p>
        </div>

        <!-- 手动参数 -->
        <div class="config-section">
          <label class="section-label"
            >手动参数<span v-if="optimize" class="tag-ignored">仅作搜索边界</span></label
          >
          <div v-if="hasSchemaParams" class="params-form">
            <template v-for="group in schemaGroups" :key="group.name">
              <div v-for="field in group.fields" :key="field.key" class="param-row">
                <label class="param-label">{{ field.label }}</label>
                <el-input-number
                  v-if="field.component === 'input-number' || !field.component"
                  :model-value="localParams[field.key] ?? undefined"
                  :min="field.min"
                  :max="field.max"
                  :step="field.step ?? 1"
                  size="small"
                  controls-position="right"
                  style="width: 100px"
                  @update:model-value="updateParam(field.key, $event)"
                />
                <el-select
                  v-else-if="field.component === 'select' && field.options"
                  :model-value="localParams[field.key]"
                  size="small"
                  style="width: 100px"
                  @update:model-value="updateParam(field.key, $event)"
                >
                  <el-option
                    v-for="opt in field.options"
                    :key="String(opt.value)"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
                <el-switch
                  v-else-if="field.component === 'switch'"
                  :model-value="!!localParams[field.key]"
                  size="small"
                  @update:model-value="updateParam(field.key, $event)"
                />
              </div>
            </template>
          </div>
          <p v-else class="section-desc muted">选择具体模型后可配置参数</p>
        </div>

        <!-- 底部操作 -->
        <div class="panel-footer">
          <el-button size="small" plain @click="resetToGlobal">重置为全局默认</el-button>
          <el-button size="small" type="primary" @click="visible = false">完成</el-button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
  .country-config-trigger {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    cursor: pointer;
  }

  .config-badge {
    max-width: 80px;
    padding: 1px 6px;
    overflow: hidden;
    font-size: 10px;
    color: var(--el-color-primary);
    text-overflow: ellipsis;
    white-space: nowrap;
    background: var(--el-color-primary-light-9);
    border-radius: 8px;
  }

  .config-hint {
    display: flex;
    align-items: center;
    opacity: 0.3;
    transition: opacity 0.15s;
  }

  .country-config-trigger:hover .config-hint {
    opacity: 0.7;
  }

  .country-config-overlay {
    position: fixed;
    inset: 0;
    z-index: 3000;
    display: flex;
    align-items: center;
    justify-content: center;
    background: color-mix(in srgb, var(--art-gray-900) 25%, transparent);
  }

  .country-config-panel {
    width: 420px;
    max-width: calc(100vw - 32px);
    max-height: calc(100vh - 80px);
    padding: 0;
    overflow-y: auto;
    background: var(--el-bg-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-lg);
  }

  .panel-header {
    position: sticky;
    top: 0;
    z-index: 1;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 18px 10px;
    background: var(--el-bg-color);
    border-bottom: 1px solid var(--el-border-color-lighter);
  }

  .panel-title {
    font-size: 14px;
    font-weight: 600;
  }

  .panel-close {
    display: flex;
    padding: 4px;
    color: var(--el-text-color-secondary);
    cursor: pointer;
    background: none;
    border: none;
  }

  .panel-close:hover {
    color: var(--el-text-color-primary);
  }

  .config-section {
    padding: 10px 18px;
    border-bottom: 1px solid var(--el-border-color-extra-light);
  }

  .section-label {
    display: block;
    margin-bottom: 6px;
    font-size: 12px;
    font-weight: 500;
    color: var(--el-text-color-secondary);
  }

  .section-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .section-row .section-label {
    margin-bottom: 0;
  }

  .section-desc {
    margin: 4px 0 0;
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .section-desc.muted {
    font-style: italic;
  }

  .tag-ignored {
    padding: 0 4px;
    margin-left: 4px;
    font-size: 10px;
    color: var(--el-color-warning);
    background: var(--el-color-warning-light-9);
    border-radius: var(--radius-xs);
  }

  .model-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .chip-more {
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .params-form {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 12px;
  }

  .param-row {
    display: flex;
    gap: 6px;
    align-items: center;
  }

  .param-label {
    min-width: 60px;
    font-size: 11px;
    color: var(--el-text-color-regular);
    white-space: nowrap;
  }

  .panel-footer {
    position: sticky;
    bottom: 0;
    display: flex;
    gap: 8px;
    justify-content: flex-end;
    padding: 12px 18px;
    background: var(--el-bg-color);
    border-top: 1px solid var(--el-border-color-lighter);
  }
</style>
