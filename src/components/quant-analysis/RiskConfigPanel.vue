<template>
  <aside class="risk-config-panel glass-card">
    <h3 class="config-title">风险参数配置</h3>
    <div class="config-fields">
      <div class="field-row">
        <label>VaR 置信水平</label>
        <el-select v-model="varConfidence" size="small" class="resp-select-sm">
          <el-option label="95%" :value="0.95" />
          <el-option label="99%" :value="0.99" />
        </el-select>
      </div>
      <div class="field-row">
        <label>计算周期</label>
        <el-select v-model="riskPeriod" size="small" class="resp-select-sm">
          <el-option label="日度" value="daily" />
          <el-option label="周度" value="weekly" />
        </el-select>
      </div>
      <div class="field-row">
        <label>基准标的</label>
        <el-select v-model="benchmark" size="small" class="resp-select-md">
          <el-option label="无（策略）" value="none" />
          <el-option label="沪深300" value="000300.SH" />
          <el-option label="上证指数" value="000001.SH" />
        </el-select>
      </div>
    </div>
    <div class="risk-legend">
      <div class="legend-item"
        ><span class="legend-dot" style="background: var(--art-error)"></span> VaR / CVaR</div
      >
      <div class="legend-item"
        ><span class="legend-dot" style="background: var(--art-warning)"></span> 波动率</div
      >
      <div class="legend-item"
        ><span class="legend-dot" style="background: var(--art-purple, #8b5cf6)"></span> Beta</div
      >
    </div>
  </aside>
</template>

<script setup lang="ts">
  defineOptions({ name: 'RiskConfigPanel' })

  const varConfidence = defineModel<number>('varConfidence', { required: true })
  const riskPeriod = defineModel<'daily' | 'weekly'>('riskPeriod', { required: true })
  const benchmark = defineModel<string>('benchmark', { required: true })
</script>

<style scoped lang="scss">
  .risk-config-panel {
    padding: 18px;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);

    .config-title {
      margin: 0 0 14px;
      font-size: 13px;
      font-weight: 700;
      color: var(--art-gray-900);
      letter-spacing: 0.03em;
    }

    .config-fields {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .field-row {
      display: flex;
      align-items: center;
      justify-content: space-between;

      label {
        font-size: 12px;
        color: var(--art-gray-600);
      }
    }

    .risk-legend {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      margin-top: 14px;
    }

    .legend-item {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 12px;
      color: var(--art-gray-600);
    }

    .legend-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
    }
  }

  /* 响应式选择器 — 小屏全宽，大屏固定宽度 */
  .resp-select-sm {
    width: 100px;
  }

  .resp-select-md {
    width: 120px;
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .resp-select-sm,
    .resp-select-md {
      width: 100%;
    }
  }
</style>
