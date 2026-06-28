<!-- ── FactorFormulaTooltip.vue ────────────────────────────────────────────
  因子公式/API文档内联帮助（C4）
  悬停或点击问号图标，弹出因子公式 + 参数说明 + 参考来源
  复用 @/constants/factor-catalog.ts 中的 formula/description 字段
  ────────────────────────────────────────────────────────────────────────── -->
<template>
  <el-popover placement="bottom-start" :width="320" trigger="hover" :show-after="300">
    <template #reference>
      <span class="fft-trigger" @click.stop>
        <i class="ri-question-line" />
      </span>
    </template>

    <div class="fft-content">
      <!-- 因子名称 -->
      <div class="fft-header">
        <span class="fft-name">{{ resolvedFactor.label || factorName }}</span>
        <el-tag v-if="resolvedFactor.category" size="small" class="ml-2">{{
          resolvedFactor.category
        }}</el-tag>
      </div>

      <!-- 描述 -->
      <p v-if="resolvedFactor.description" class="fft-desc">{{ resolvedFactor.description }}</p>

      <!-- 公式 -->
      <div v-if="resolvedFactor.formula" class="fft-formula">
        <span class="fft-section-label">公式</span>
        <code class="fft-code">{{ resolvedFactor.formula }}</code>
      </div>

      <!-- 实现状态 -->
      <div class="fft-status">
        <el-tag :type="resolvedFactor.implemented ? 'success' : 'info'" size="small">
          {{ resolvedFactor.implemented ? '已实现' : '未实现' }}
        </el-tag>
      </div>

      <!-- 参考来源 -->
      <div v-if="reference" class="fft-ref">
        <span class="fft-section-label">参考</span>
        <span class="fft-ref-text">{{ reference }}</span>
      </div>
    </div>
  </el-popover>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { FACTOR_CATALOG, type FactorCatalogItem } from '@/constants/factor-catalog'

  const props = defineProps<{
    /** 因子名（如 alpha001） */
    factorName: string
    /** 直接传入因子目录项（可选，优先于 factorName 查找） */
    factor?: FactorCatalogItem
  }>()

  /** 解析因子目录项 */
  const resolvedFactor = computed(() => {
    if (props.factor) return props.factor
    return (
      FACTOR_CATALOG.find((f) => f.value === props.factorName) ?? {
        value: props.factorName,
        label: props.factorName,
        description: '',
        category: '',
        implemented: false
      }
    )
  })

  /** 参考来源 */
  const reference = computed(() => {
    if (resolvedFactor.value.value?.startsWith('alpha')) {
      return 'WorldQuant 101 Formulaic Alphas (Kakushadze, 2015)'
    }
    return ''
  })
</script>

<style lang="scss" scoped>
  .fft-trigger {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    font-size: 13px;
    color: var(--art-gray-400);
    cursor: pointer;
    border-radius: 50%;
    transition: color 0.15s;

    &:hover {
      color: var(--el-color-primary);
    }
  }

  .fft-content {
    font-size: 13px;
    line-height: 1.6;
  }

  .fft-header {
    display: flex;
    align-items: center;
    margin-bottom: 8px;
  }

  .fft-name {
    font-size: 14px;
    font-weight: 700;
  }

  .fft-desc {
    margin: 0 0 10px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .fft-section-label {
    display: block;
    margin-bottom: 4px;
    font-size: 11px;
    font-weight: 600;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  .fft-formula {
    margin-bottom: 10px;
  }

  .fft-code {
    display: block;
    padding: 8px 10px;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 11px;
    line-height: 1.5;
    color: var(--art-gray-700);
    word-break: break-all;
    white-space: pre-wrap;
    background: var(--el-fill-color-light);
    border-radius: 6px;
  }

  .fft-status {
    margin-bottom: 10px;
  }

  .fft-ref {
    .fft-ref-text {
      font-size: 11px;
      color: var(--art-gray-500);
    }
  }
</style>
