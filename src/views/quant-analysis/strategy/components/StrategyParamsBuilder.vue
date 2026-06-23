<template>
  <div class="sr-params-section">
    <div class="sr-code-header sr-code-header--params">
      <div>
        <label class="quant-label">结构化参数</label>
        <p class="sr-section-helper"
          >真正的单行编辑器：每个参数占一整行，像配置表一样快速维护。键名需与策略代码中的 `params` /
          `self.p.xxx` 保持一致。</p
        >
      </div>
      <div class="sr-code-actions">
        <span class="sr-code-hint">策略回测将按这里的定义自动生成表单</span>
        <button
          v-if="params.length > 1"
          class="sr-param-toolbar-btn"
          type="button"
          @click="p.collapseAllParams()"
        >
          <i class="ri-align-vertically"></i>
          <span>折叠全部</span>
        </button>
        <button
          v-if="params.length > 1"
          class="sr-param-toolbar-btn"
          type="button"
          @click="p.expandAllParams()"
        >
          <i class="ri-unfold-vertical-line"></i>
          <span>展开全部</span>
        </button>
        <button class="sr-add-param-btn" type="button" @click="p.addParam()">
          <i class="ri-add-line"></i>
          <span>添加参数</span>
        </button>
      </div>
    </div>

    <div ref="paramsBuilderRef" class="sr-params-builder">
      <div v-if="params.length" class="sr-params-stack">
        <div
          v-for="(pair, pairIndex) in p.paramPairs.value"
          :key="`pair_${pairIndex}`"
          class="sr-param-row"
        >
          <div
            v-for="entry in pair"
            :key="p.getParamUiId(entry.param, entry.index)"
            class="sr-param-card"
            :class="[
              `is-${entry.param.type}`,
              {
                'is-required': !!entry.param.required && entry.param.type !== 'boolean',
                'is-collapsed': p.isParamCollapsed(entry.param, entry.index)
              }
            ]"
          >
            <!-- Card Header -->
            <div class="sr-param-card__head">
              <div class="sr-param-card__identity">
                <span class="sr-param-card__badge">{{
                  paramTypeMeta(entry.param.type).short
                }}</span>
                <div class="sr-param-card__title">
                  <div class="sr-param-card__title-main">
                    <strong>{{
                      entry.param.label || entry.param.key || `参数 ${entry.index + 1}`
                    }}</strong>
                    <div class="sr-param-card__chips sr-param-card__chips--inline">
                      <span class="sr-param-chip">#{{ entry.index + 1 }}</span>
                      <span v-if="entry.param.type !== 'boolean'" class="sr-param-chip">{{
                        entry.param.required ? '必填' : '可选'
                      }}</span>
                      <span v-else class="sr-param-chip">布尔开关</span>
                    </div>
                  </div>
                  <span
                    >{{ paramTypeMeta(entry.param.type).label }} ·
                    {{ entry.param.key || `field_${entry.index + 1}` }}</span
                  >
                </div>
              </div>
              <div class="sr-param-card__head-side">
                <div class="sr-param-card__actions">
                  <button
                    class="sr-icon-btn"
                    type="button"
                    @click="p.toggleParamCollapsed(entry.param, entry.index)"
                  >
                    <i
                      :class="
                        p.isParamCollapsed(entry.param, entry.index)
                          ? 'ri-add-line'
                          : 'ri-subtract-line'
                      "
                    ></i>
                  </button>
                  <button class="sr-icon-btn" type="button" @click="p.duplicateParam(entry.index)">
                    <i class="ri-file-copy-line"></i>
                  </button>
                  <button
                    class="sr-icon-btn sr-icon-btn--danger"
                    type="button"
                    @click="p.removeParam(entry.index)"
                  >
                    <i class="ri-delete-bin-line"></i>
                  </button>
                </div>
              </div>
            </div>

            <!-- Collapsed Summary -->
            <div v-if="p.isParamCollapsed(entry.param, entry.index)" class="sr-param-card__summary">
              <span class="sr-param-summary-pill sr-param-summary-pill--primary"
                ><i class="ri-key-2-line"></i>
                {{ entry.param.key || `field_${entry.index + 1}` }}</span
              >
              <span class="sr-param-summary-pill"
                ><i class="ri-price-tag-3-line"></i>
                {{ paramTypeMeta(entry.param.type).label }}</span
              >
              <span
                v-if="entry.param.type === 'integer' || entry.param.type === 'number'"
                class="sr-param-summary-pill"
                ><i class="ri-settings-line"></i> 默认 {{ entry.param.defaultValue ?? '—' }}</span
              >
              <span v-else-if="entry.param.type === 'boolean'" class="sr-param-summary-pill"
                ><i class="ri-toggle-line"></i> 默认
                {{ entry.param.defaultValue ? '是' : '否' }}</span
              >
              <span v-else-if="entry.param.type === 'select'" class="sr-param-summary-pill"
                ><i class="ri-list-check-2"></i>
                {{ (entry.param.options || []).length }} 个选项</span
              >
              <span v-else class="sr-param-summary-pill"
                ><i class="ri-text"></i> {{ entry.param.placeholder || '无占位提示' }}</span
              >
              <span
                v-if="entry.param.description"
                class="sr-param-summary-pill sr-param-summary-pill--wide"
                ><i class="ri-file-text-line"></i> {{ entry.param.description }}</span
              >
            </div>

            <!-- Expanded Fields -->
            <template v-else>
              <div class="sr-param-card__grid sr-param-card__grid--main">
                <div class="sr-param-field">
                  <label>显示名</label>
                  <el-input v-model="entry.param.label" placeholder="快线周期" />
                </div>
                <div class="sr-param-field">
                  <label>键名（根据策略代码自动同步）</label>
                  <el-input v-model="entry.param.key" placeholder="fast_period" disabled />
                </div>
                <div class="sr-param-field">
                  <label>类型</label>
                  <el-select v-model="entry.param.type" placeholder="参数类型">
                    <el-option label="整数" value="integer" />
                    <el-option label="数值" value="number" />
                    <el-option label="布尔" value="boolean" />
                    <el-option label="下拉" value="select" />
                    <el-option label="文本" value="text" />
                  </el-select>
                </div>
                <div class="sr-param-field sr-param-field--required">
                  <label>参数状态</label>
                  <div class="sr-param-required-box">
                    <el-checkbox
                      v-if="entry.param.type !== 'boolean'"
                      :model-value="!!entry.param.required"
                      @update:model-value="
                        (val: CheckboxValueType) => (entry.param.required = !!val)
                      "
                      >此参数为必填项</el-checkbox
                    >
                    <span v-else class="sr-param-required-cell__muted"
                      >布尔参数默认以开关形式提供</span
                    >
                  </div>
                </div>
              </div>

              <div class="sr-param-card__detail sr-param-card__detail--stack">
                <!-- Numeric -->
                <div
                  v-if="entry.param.type === 'integer' || entry.param.type === 'number'"
                  class="sr-param-inline-meta sr-param-inline-meta--numeric"
                >
                  <div class="sr-param-field">
                    <label>默认值</label>
                    <el-input-number
                      :model-value="
                        typeof entry.param.defaultValue === 'number' ? entry.param.defaultValue : 0
                      "
                      :step="entry.param.type === 'integer' ? 1 : 0.1"
                      controls-position="right"
                      @update:model-value="
                        (val: number | undefined) => (entry.param.defaultValue = val ?? 0)
                      "
                    />
                  </div>
                  <div class="sr-param-field">
                    <label>说明</label>
                    <el-input
                      v-model="entry.param.description"
                      placeholder="例如：用于控制快线窗口长度"
                    />
                  </div>
                </div>
                <!-- Boolean -->
                <div
                  v-else-if="entry.param.type === 'boolean'"
                  class="sr-param-inline-meta sr-param-inline-meta--boolean"
                >
                  <div class="sr-param-field">
                    <label>默认值</label>
                    <el-select
                      :model-value="entry.param.defaultValue === true"
                      @update:model-value="(value) => (entry.param.defaultValue = value === true)"
                    >
                      <el-option label="是" :value="true" />
                      <el-option label="否" :value="false" />
                    </el-select>
                  </div>
                  <div class="sr-param-field sr-param-field--span-full">
                    <label>说明</label>
                    <el-input
                      v-model="entry.param.description"
                      placeholder="例如：开启后允许参考更高周期信号"
                    />
                  </div>
                </div>
                <!-- Select -->
                <div
                  v-else-if="entry.param.type === 'select'"
                  class="sr-param-inline-meta sr-param-inline-meta--select"
                >
                  <div class="sr-param-field">
                    <label>默认值</label>
                    <el-input
                      :model-value="String(entry.param.defaultValue ?? '')"
                      placeholder="默认值"
                      @update:model-value="(value) => (entry.param.defaultValue = value)"
                    />
                  </div>
                  <div class="sr-param-field sr-param-field--span-full">
                    <label>选项（每行一个值，回车分隔）</label>
                    <el-input
                      :model-value="p.paramOptionsText.value[entry.index] || ''"
                      type="textarea"
                      :rows="3"
                      placeholder="例如：&#10;1d&#10;1w&#10;1m"
                      @update:model-value="
                        (val: string) => {
                          p.paramOptionsText.value[entry.index] = val
                          p.onOptionsTextChange(entry.index)
                        }
                      "
                    />
                  </div>
                  <div class="sr-param-field sr-param-field--span-full">
                    <label>说明</label>
                    <el-input
                      v-model="entry.param.description"
                      placeholder="例如：控制运行周期或信号源枚举"
                    />
                  </div>
                </div>
                <!-- Text -->
                <div v-else class="sr-param-inline-meta sr-param-inline-meta--text">
                  <div class="sr-param-field">
                    <label>默认值</label>
                    <el-input
                      :model-value="String(entry.param.defaultValue ?? '')"
                      placeholder="默认值"
                      @update:model-value="(value) => (entry.param.defaultValue = value)"
                    />
                  </div>
                  <div class="sr-param-field">
                    <label>占位提示</label>
                    <el-input v-model="entry.param.placeholder" placeholder="请输入参数值" />
                  </div>
                  <div class="sr-param-field sr-param-field--span-full">
                    <label>说明</label>
                    <el-input
                      v-model="entry.param.description"
                      placeholder="例如：补充说明这个文本参数的用途"
                    />
                  </div>
                </div>
              </div>
            </template>
          </div>
          <!-- Placeholder for odd items -->
          <div
            v-if="pair.length === 1"
            class="sr-param-card sr-param-card--placeholder"
            aria-hidden="true"
          ></div>
        </div>
      </div>

      <div v-else class="sr-params-empty">
        <i class="ri-settings-line"></i>
        <div>
          <strong>尚未定义结构化参数</strong>
          <p>添加后，回测页会自动生成对应策略参数表单。</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import type { CheckboxValueType } from '@/utils/element'
  import { useStrategyParams } from '../composables/useStrategyParams'
  import { paramTypeMeta, type StrategyParameterField } from '../utils/strategyTransformers'

  const props = defineProps<{
    /** 草稿参数数组 */
    params: StrategyParameterField[]
    /** 草稿代码（用于按代码同步） */
    code: string
  }>()

  const emit = defineEmits<{
    'sync-from-code': []
  }>()

  const paramsBuilderRef = ref<HTMLElement>()

  const params = computed(() => props.params)
  const code = computed(() => props.code)

  const p = useStrategyParams({
    getParams: () => props.params,
    getCode: () => props.code,
    scrollToBuilder: () => {
      paramsBuilderRef.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  })

  // 暴露给父组件使用
  defineExpose({
    syncFromCode: () => p.syncParamKeysFromCode()
  })
</script>

<style lang="scss" scoped>
  @use 'sass:map';
  // 参数类型配色
  $param-type-colors: (
    'integer': (
      accent: #3b82f6,
      bg: rgba(59, 130, 246, 0.08),
      border: rgba(59, 130, 246, 0.3)
    ),
    'number': (
      accent: #8b5cf6,
      bg: rgba(139, 92, 246, 0.08),
      border: rgba(139, 92, 246, 0.3)
    ),
    'boolean': (
      accent: #10b981,
      bg: rgba(16, 185, 129, 0.08),
      border: rgba(16, 185, 129, 0.3)
    ),
    'select': (
      accent: #f59e0b,
      bg: rgba(245, 158, 11, 0.08),
      border: rgba(245, 158, 11, 0.3)
    ),
    'text': (
      accent: #64748b,
      bg: rgba(100, 116, 139, 0.08),
      border: rgba(100, 116, 139, 0.3)
    )
  );

  .sr-params-section {
    padding: 16px;
  }

  .sr-params-builder {
    margin-top: 12px;
  }

  .sr-params-stack {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .sr-param-row {
    display: flex;
    gap: 12px;
    width: 100%;
  }

  // ── 参数卡片基础 ────────────────────────────────
  .sr-param-card {
    flex: 1;
    min-width: 0;
    background: var(--quant-surface-2, rgba(255, 255, 255, 0.6));
    border: 1px solid var(--art-card-border, rgba(148, 163, 184, 0.22));
    border-radius: 12px;
    padding: 0;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
    position: relative;
    overflow: hidden;

    // 类型左色条
    @each $type, $colors in $param-type-colors {
      &.is-#{$type} {
        border-left: 3px solid map.get($colors, accent);

        &::before {
          content: '';
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          height: 60px;
          background: linear-gradient(180deg, map.get($colors, bg), transparent);
          pointer-events: none;
        }

        .sr-param-card__badge {
          background: map.get($colors, accent);
          color: #fff;
          box-shadow: 0 2px 8px map.get($colors, accent);
        }

        .sr-param-card__actions .sr-icon-btn:hover {
          background: map.get($colors, bg);
          color: map.get($colors, accent);
        }
      }
    }

    // 必填参数增强
    &.is-required {
      .sr-param-card__title-main strong {
        position: relative;

        &::after {
          content: '';
          position: absolute;
          bottom: 2px;
          left: 0;
          right: 0;
          height: 2px;
          background: var(--el-color-danger, #f56c6c);
          border-radius: 1px;
          opacity: 0.6;
        }
      }
    }

    &:hover {
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
      transform: translateY(-1px);
      border-color: rgba(148, 163, 184, 0.35);
    }

    &.is-collapsed {
      background: var(--quant-surface-3, rgba(241, 245, 249, 0.5));
      padding: 12px;

      &::before {
        display: none;
      }
    }
  }

  // ── 卡片头部 ────────────────────────────────────
  .sr-param-card__head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    padding: 14px 14px 10px;
    gap: 10px;
  }

  .sr-param-card__identity {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }

  .sr-param-card__badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 36px;
    height: 22px;
    padding: 0 8px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 700;
    font-family: var(--quant-font-mono, 'Fira Code', monospace);
    letter-spacing: 0.5px;
    background: var(--el-color-primary, #409eff);
    color: #fff;
    flex-shrink: 0;
  }

  .sr-param-card__title {
    min-width: 0;
  }

  .sr-param-card__title-main {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;

    strong {
      font-size: 14px;
      font-weight: 600;
      color: var(--art-gray-800, #1e293b);
      line-height: 1.4;
    }
  }

  .sr-param-card__chips {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }

  .sr-param-chip {
    display: inline-flex;
    align-items: center;
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 500;
    background: rgba(148, 163, 184, 0.12);
    color: var(--art-gray-500, #64748b);
    border: 1px solid rgba(148, 163, 184, 0.15);
  }

  .sr-param-card > .sr-param-card__head > .sr-param-card__identity > .sr-param-card__title > span {
    display: block;
    margin-top: 2px;
    font-size: 12px;
    color: var(--art-gray-400, #94a3b8);
    font-family: var(--quant-font-mono, 'Fira Code', monospace);
  }

  .sr-param-card__head-side {
    flex-shrink: 0;
  }

  .sr-param-card__actions {
    display: flex;
    gap: 4px;
  }

  .sr-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--art-gray-400, #94a3b8);
    cursor: pointer;
    transition: all 0.15s ease;

    &:hover {
      background: rgba(148, 163, 184, 0.12);
      color: var(--art-gray-700, #334155);
    }

    &--danger:hover {
      background: rgba(245, 108, 108, 0.1);
      color: var(--el-color-danger, #f56c6c);
    }
  }

  // ── 折叠摘要 ────────────────────────────────────
  .sr-param-card__summary {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 0 14px 14px;
  }

  .sr-param-summary-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    background: rgba(148, 163, 184, 0.08);
    color: var(--art-gray-600, #475569);
    border: 1px solid rgba(148, 163, 184, 0.12);

    i {
      font-size: 13px;
      opacity: 0.7;
    }

    &--primary {
      background: rgba(64, 158, 255, 0.1);
      color: var(--el-color-primary, #409eff);
      border-color: rgba(64, 158, 255, 0.2);
      font-family: var(--quant-font-mono, 'Fira Code', monospace);
      font-weight: 600;
    }

    &--wide {
      flex: 1;
      min-width: 120px;
    }
  }

  // ── 展开表单区 ──────────────────────────────────
  .sr-param-card__grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    padding: 0 14px 14px;

    &--main {
      border-top: 1px solid rgba(148, 163, 184, 0.1);
      padding-top: 12px;
    }
  }

  .sr-param-field {
    display: flex;
    flex-direction: column;
    gap: 4px;

    label {
      font-size: 11px;
      font-weight: 600;
      color: var(--art-gray-500, #64748b);
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    &--span-full {
      grid-column: 1 / -1;
    }

    &--required {
      // 必填字段视觉提示
    }
  }

  .sr-param-required-box {
    display: flex;
    align-items: center;

    .sr-param-required-cell__muted {
      font-size: 12px;
      color: var(--art-gray-400, #94a3b8);
    }
  }

  .sr-param-inline-meta {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    padding: 0 14px 14px;
    border-top: 1px dashed rgba(148, 163, 184, 0.1);

    &--select,
    &--text {
      grid-template-columns: 1fr;
    }

    &--boolean {
      grid-template-columns: 1fr;
    }
  }

  // ── 空状态 ──────────────────────────────────────
  .sr-params-empty {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 24px;
    border: 2px dashed var(--art-card-border, rgba(148, 163, 184, 0.22));
    border-radius: 12px;
    background: rgba(148, 163, 184, 0.04);

    i {
      font-size: 32px;
      color: var(--art-gray-300, #cbd5e1);
    }

    strong {
      display: block;
      color: var(--art-gray-600, #475569);
      margin-bottom: 4px;
    }

    p {
      font-size: 13px;
      color: var(--art-gray-400, #94a3b8);
      margin: 0;
    }
  }

  // ── 占位卡片 ────────────────────────────────────
  .sr-param-card--placeholder {
    visibility: hidden;
    pointer-events: none;
  }

  // ── 暗黑模式 ────────────────────────────────────
  :global(html.dark) {
    .sr-param-card {
      background: rgba(30, 41, 59, 0.6);
      border-color: rgba(148, 163, 184, 0.12);

      @each $type, $colors in $param-type-colors {
        &.is-#{$type} {
          background: rgba(30, 41, 59, 0.6);

          .sr-param-card__title-main strong {
            color: var(--art-gray-100, #f1f5f9);
          }
        }
      }

      &:hover {
        background: rgba(30, 41, 59, 0.8);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
      }

      &.is-collapsed {
        background: rgba(15, 23, 42, 0.6);
      }
    }

    .sr-param-chip {
      background: rgba(148, 163, 184, 0.08);
      color: var(--art-gray-300, #cbd5e1);
      border-color: rgba(148, 163, 184, 0.1);
    }

    .sr-param-summary-pill {
      background: rgba(148, 163, 184, 0.08);
      color: var(--art-gray-300, #cbd5e1);

      &--primary {
        background: rgba(59, 130, 246, 0.15);
      }
    }

    .sr-param-field label {
      color: var(--art-gray-400, #94a3b8);
    }

    .sr-param-required-cell__muted {
      color: var(--art-gray-500, #64748b);
    }

    .sr-params-empty {
      background: rgba(15, 23, 42, 0.4);
      border-color: rgba(148, 163, 184, 0.1);

      i {
        color: var(--art-gray-600, #475569);
      }
    }

    .sr-icon-btn {
      color: var(--art-gray-400, #94a3b8);

      &:hover {
        background: rgba(148, 163, 184, 0.1);
        color: var(--art-gray-200, #e2e8f0);
      }

      &--danger:hover {
        background: rgba(245, 108, 108, 0.15);
        color: var(--el-color-danger, #f56c6c);
      }
    }
  }
</style>
