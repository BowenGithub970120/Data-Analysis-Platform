<template>
  <div class="indicator-selector">
    <div class="indicator-selector__title">技术指标</div>
    <div class="indicator-selector__list">
      <!-- 主图指标（单击切换显示 / 双击调整参数） -->
      <ElTag
        v-for="k in MAIN_KEYS"
        :key="k"
        class="indicator-selector__tag"
        :class="{ 'is-active': isEnabled(k) }"
        :type="isEnabled(k) ? 'primary' : 'info'"
        :effect="'plain'"
        size="small"
        :title="'单击切换显示，双击调整参数'"
        @click.stop="toggle(k)"
        @dblclick.stop="openParams(k)"
      >
        {{ LABEL_MAP[k] }}
      </ElTag>

      <!-- 副图指标（单击切换显示 / 双击调整参数） -->
      <ElDivider direction="vertical" />
      <ElTag
        v-for="k in SUB_KEYS"
        :key="k"
        class="indicator-selector__tag"
        :class="{ 'is-active': isEnabled(k) }"
        :type="isEnabled(k) ? 'warning' : 'info'"
        :effect="'plain'"
        size="small"
        :title="'单击切换显示，双击调整参数'"
        @click.stop="toggle(k)"
        @dblclick.stop="openParams(k)"
      >
        {{ LABEL_MAP[k] }}
      </ElTag>

      <ElButton size="small" type="primary" plain @click="$emit('openInsight')">
        <i class="ri:eye-line" style="margin-right: 4px" />查看解读
      </ElButton>
    </div>

    <!-- 参数配置浮窗 -->
    <ElDialog
      v-model="dialogVisible"
      :title="activeKey ? LABEL_MAP[activeKey] + ' 参数' : ''"
      width="380px"
      align-center
    >
      <div v-if="activeKey" class="indicator-params">
        <template v-for="(p, idx) in paramFields" :key="String(idx)">
          <div class="param-row">
            <span class="param-label">{{ p.label }}</span>
            <ElInputNumber
              :model-value="getParamValue(p.key)"
              :min="p.min"
              :max="p.max"
              :step="p.step"
              controls-position="right"
              size="small"
              style="width: 160px"
              @update:model-value="setParamValue(p.key, $event)"
            />
            <span class="param-hint">{{ p.hint }}</span>
          </div>
        </template>
      </div>
      <template #footer>
        <ElButton size="small" @click="dialogVisible = false">取消</ElButton>
        <ElButton size="small" type="primary" @click="applyParams">应用</ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, reactive, computed, watch } from 'vue'
  import type { IndicatorConfig } from '../composables/useKlineIndicators'

  const props = defineProps<{ config: IndicatorConfig }>()
  const emit = defineEmits<{
    (e: 'update:config', cfg: IndicatorConfig): void
    (e: 'openInsight'): void
  }>()

  const LABEL_MAP: Record<keyof IndicatorConfig, string> = {
    ma: 'MA 均线',
    ema: 'EMA 指数均线',
    boll: '布林带',
    rsi: 'RSI 相对强弱',
    macd: 'MACD 异同移动平均',
    kdj: 'KDJ 随机指标',
    atr: 'ATR 真实波幅'
  }

  const MAIN_KEYS: (keyof IndicatorConfig)[] = ['ma', 'ema', 'boll']
  const SUB_KEYS: (keyof IndicatorConfig)[] = ['rsi', 'macd', 'kdj', 'atr']

  const cfg = props.config

  const dialogVisible = ref(false)
  const activeKey = ref<keyof IndicatorConfig | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const tempCfg = reactive<Partial<Record<keyof IndicatorConfig, any>>>({})

  interface ParamField {
    key: string
    label: string
    min: number
    max: number
    step: number
    hint: string
  }

  const paramConfig: Record<keyof IndicatorConfig, ParamField[]> = {
    ma: [
      { key: 'shortPeriod', label: '短周期', min: 2, max: 60, step: 1, hint: '常用 5/10' },
      { key: 'longPeriod', label: '长周期', min: 5, max: 250, step: 1, hint: '常用 20/60' }
    ],
    ema: [{ key: 'period', label: '周期', min: 2, max: 250, step: 1, hint: '常用 12/26' }],
    boll: [
      { key: 'period', label: '周期', min: 5, max: 120, step: 1, hint: '常用 20' },
      { key: 'stdDev', label: '标准差倍数', min: 0.5, max: 5, step: 0.1, hint: '常用 2' }
    ],
    rsi: [{ key: 'period', label: '周期', min: 5, max: 60, step: 1, hint: '常用 14' }],
    atr: [{ key: 'period', label: '周期', min: 5, max: 60, step: 1, hint: '常用 14' }],
    macd: [
      { key: 'fast', label: '快线周期', min: 2, max: 60, step: 1, hint: '常用 12' },
      { key: 'slow', label: '慢线周期', min: 2, max: 120, step: 1, hint: '常用 26' },
      { key: 'signal', label: '信号线周期', min: 2, max: 60, step: 1, hint: '常用 9' }
    ],
    kdj: [
      { key: 'n', label: 'N 周期', min: 3, max: 60, step: 1, hint: '常用 9' },
      { key: 'm1', label: 'M1 周期', min: 2, max: 30, step: 1, hint: '常用 3' },
      { key: 'm2', label: 'M2 周期', min: 2, max: 30, step: 1, hint: '常用 3' }
    ]
  }

  const paramFields = computed<ParamField[]>(() =>
    activeKey.value ? paramConfig[activeKey.value] : []
  )

  function isEnabled(k: keyof IndicatorConfig): boolean {
    return (cfg[k] as { enabled: boolean }).enabled
  }

  function toggle(k: keyof IndicatorConfig) {
    emit('update:config', {
      ...cfg,
      [k]: { ...(cfg[k] as object), enabled: !isEnabled(k) }
    } as IndicatorConfig)
  }

  function openParams(k: keyof IndicatorConfig) {
    activeKey.value = k
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    tempCfg[k] = { ...(cfg[k] as object) } as any
    dialogVisible.value = true
  }

  watch(dialogVisible, (v) => {
    if (!v) activeKey.value = null
  })

  function getParamValue(key: string): number | undefined {
    if (!activeKey.value) return undefined
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const bucket: Record<string, any> | undefined = tempCfg[activeKey.value]
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
    return bucket ? (bucket as any)[key] : undefined
  }
  function setParamValue(key: string, value: number | undefined) {
    if (!activeKey.value) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const bucket: Record<string, any> = tempCfg[activeKey.value] ?? {}
    bucket[key] = value
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    tempCfg[activeKey.value] = bucket as any
  }

  function applyParams() {
    if (!activeKey.value) return
    emit('update:config', {
      ...cfg,
      [activeKey.value]: { ...(cfg[activeKey.value] as object), ...tempCfg[activeKey.value] }
    } as IndicatorConfig)
    dialogVisible.value = false
  }
</script>

<style scoped lang="scss">
  .indicator-selector {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 8px 12px;
    margin-bottom: 12px;
    background: var(--bg-panel);
    border-radius: 4px;

    &__title {
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      white-space: nowrap;
    }

    &__list {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }

    &__tag {
      cursor: pointer;
      user-select: none;
      transition: all 0.2s;

      &.is-active {
        box-shadow: 0 1px 3px var(--art-primary);
      }

      &:hover {
        transform: translateY(-1px);
      }
    }

    &__caret {
      margin-left: 2px;
      font-weight: 600;
      color: inherit;
      opacity: 0.5;
    }
  }

  .indicator-params {
    .param-row {
      display: flex;
      gap: 12px;
      align-items: center;
      padding: 8px 0;
      border-bottom: 1px solid var(--default-border);

      &:last-child {
        border-bottom: none;
      }
    }

    .param-label {
      width: 80px;
      font-size: 13px;
      color: var(--el-text-color-regular);
      white-space: nowrap;
    }

    .param-hint {
      margin-left: 8px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }
</style>
