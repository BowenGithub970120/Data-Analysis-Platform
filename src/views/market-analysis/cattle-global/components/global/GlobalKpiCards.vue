<!--
  GlobalKpiCards — 全球 dashboard 顶部 KPI 卡片
  显示中国最新年度关键指标(USDA PS&D KPI 待接入)
-->
<template>
  <div class="cgv2-global-kpi">
    <div v-for="kpi in kpis" :key="kpi.key" class="cgv2-global-kpi__card">
      <div class="cgv2-global-kpi__label">{{ kpi.label }}</div>
      <div class="cgv2-global-kpi__value">
        <span class="cgv2-global-kpi__number">{{ kpi.display }}</span>
        <span class="cgv2-global-kpi__unit">{{ kpi.unit }}</span>
      </div>
      <div class="cgv2-global-kpi__meta">
        {{ kpi.meta }}
        <span v-if="(kpi as any).manualStatus" class="cgv2-global-kpi__manual-tag">{{
          (kpi as any).manualStatus
        }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * GlobalKpiCards — 顶部 KPI 速览
   * 当前显示中国最新年度(2029)关键指标。
   * 待 USDA PS&D 接入后,可扩展为多国 KPI 切换。
   */
  defineOptions({ name: 'GlobalKpiCards' })

  import { computed } from 'vue'
  import type { GlobalKpiData } from '@/types/cattle-global'

  const props = defineProps<{ data: GlobalKpiData }>()

  const kpi = computed(() => props.data?.chinaKpi)

  const kpis = computed(() => {
    if (!kpi.value) return []
    return [
      {
        key: 'endingInventory',
        label: '实际期末存栏',
        display: formatNum(kpi.value.实际期末存栏),
        unit: '千头',
        meta: `中国 ${kpi.value.latestYear}`
      },
      {
        key: 'slaughter',
        label: '实际总屠宰量',
        display: formatNum(kpi.value.实际总屠宰量),
        unit: '千头',
        meta: `中国 ${kpi.value.latestYear}`
      },
      {
        key: 'production',
        label: '牛肉总产量',
        display: formatNum(kpi.value.牛肉总产量),
        unit: '千吨',
        meta: `中国 ${kpi.value.latestYear}`
      },
      {
        key: 'imports',
        label: '进口量',
        display: formatNum(kpi.value.进口量),
        unit: '千吨',
        meta: `中国 ${kpi.value.latestYear}`
      },
      {
        key: 'totalSupply',
        label: '总供给',
        display: formatNum(kpi.value.总供给),
        unit: '千吨',
        meta: `中国 ${kpi.value.latestYear}`
      },
      {
        key: 'gap',
        label: '供需缺口',
        display: formatNum(kpi.value.供需缺口),
        unit: '千吨',
        meta: `中国 ${kpi.value.latestYear}`,
        negative: kpi.value.供需缺口 < 0
      }
    ]
  })

  function formatNum(v: number | undefined): string {
    if (v == null) return '—'
    return v.toLocaleString('en-US', { maximumFractionDigits: 0 })
  }
</script>

<style scoped lang="scss">
  .cgv2-global-kpi {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 12px;
  }

  .cgv2-global-kpi__card {
    padding: 12px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
    transition: box-shadow 0.15s;

    &:hover {
      box-shadow: 0 2px 8px rgb(0 0 0 / 4%);
    }
  }

  .cgv2-global-kpi__label {
    margin-bottom: 4px;
    font-size: 12px;
    color: var(--text-muted);
  }

  .cgv2-global-kpi__value {
    display: flex;
    gap: 4px;
    align-items: baseline;
    margin-bottom: 4px;
  }

  .cgv2-global-kpi__number {
    font-size: 22px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--primary-text);
  }

  .cgv2-global-kpi__unit {
    font-size: 12px;
    color: var(--text-muted);
  }

  .cgv2-global-kpi__meta {
    font-size: 11px;
    color: var(--text-muted);
  }

  .cgv2-global-kpi__manual-tag {
    display: inline-block;
    padding: 1px 6px;
    margin-left: 6px;
    font-size: 10px;
    font-weight: 500;
    color: #92400e;
    vertical-align: middle;
    background: #fef3c7;
    border: 1px solid #fcd34d;
    border-radius: 4px;
  }
</style>
