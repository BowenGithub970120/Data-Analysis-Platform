<!--
  ClimateDashboard — 气候 5 段仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + CLIMATE_CHAIN_SECTIONS 配置。
  impact 插槽：渲染"影响传导速查卡"（气候对牧业的影响）。
  Monitor 段 defaultOpen=false（既有行为）。

  重构后 5 段（A/B/C/D/E）由配置数组声明，新增/删除/重排只改 1 个常量。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="CLIMATE_CHAIN_SECTIONS"
    :skeleton-rows="5"
    empty-title="暂无气候数据"
    empty-description="气候聚合数据暂不可用"
    @retry="$emit('retry')"
  >
    <!-- 影响传导速查卡 — 透过 #impact 插槽注入（BaseDashboard 在 sections 之前渲染） -->
    <template #impact>
      <div class="cgv2-climate-impact">
        <div class="cgv2-climate-impact__title">气候信号 → 牧区影响 速查</div>
        <div class="cgv2-climate-impact__grid">
          <div
            v-for="item in signalItems"
            :key="item.name"
            class="cgv2-climate-impact__item"
          >
            <el-tag :type="item.tagType" size="small" effect="dark">{{ item.name }}</el-tag>
            <span class="cgv2-climate-impact__status">{{ item.status }}</span>
            <span class="cgv2-climate-impact__region">{{ item.region }}</span>
          </div>
        </div>
      </div>
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard — 气候 5 段仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + CLIMATE_CHAIN_SECTIONS 接管。
   * 影响传导速查卡 透过 #impact 插槽注入。
   * 5 段默认状态：enso/amplifier/regional/background=展开，monitor=折叠。
   */
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import { CLIMATE_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import {
    computeEnsoDiagnosis,
    computeIodDiagnosis,
    computePdoAmoDiagnosis,
    computeMjoDiagnosis
  } from '@/utils/cattle-global/climate-aggregator'

  defineOptions({ name: 'ClimateDashboard' })

  const props = defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  const ensoDiag = computed(() => computeEnsoDiagnosis(props.data))
  const iodDiag = computed(() => computeIodDiagnosis(props.data))
  const pdoDiag = computed(() => computePdoAmoDiagnosis(props.data))
  const mjoDiag = computed(() => computeMjoDiagnosis(props.data))

  interface SignalItem {
    name: string
    status: string
    region: string
    tagType: 'danger' | 'warning' | 'primary' | 'info' | 'success'
  }

  const signalItems = computed<SignalItem[]>(() => [
    {
      name: 'ENSO',
      status: ensoDiag.value?.phase === 'El Niño'
        ? '厄尔尼诺'
        : ensoDiag.value?.phase === 'La Niña'
          ? '拉尼娜'
          : '中性',
      region: '巴西南部 / 阿根廷 / 澳洲东部',
      tagType: ensoDiag.value?.phase === 'El Niño'
        ? 'danger'
        : ensoDiag.value?.phase === 'La Niña'
          ? 'primary'
          : 'info'
    },
    {
      name: 'IOD',
      status: iodDiag.value?.phase === 'Positive IOD'
        ? '正相位'
        : iodDiag.value?.phase === 'Negative IOD'
          ? '负相位'
          : iodDiag.value?.phase === 'Off-Season'
            ? '休眠期'
            : '中性',
      region: '澳洲全境 / 东非',
      tagType: iodDiag.value?.phase === 'Positive IOD'
        ? 'warning'
        : iodDiag.value?.phase === 'Negative IOD'
          ? 'primary'
          : 'info'
    },
    {
      name: 'PDO',
      status: pdoDiag.value?.pdoPhase === 'Positive' ? '正相位' : pdoDiag.value?.pdoPhase === 'Negative' ? '负相位' : '无数据',
      region: 'ENSO 放大/衰减',
      tagType: pdoDiag.value?.pdoPhase === 'Positive' ? 'danger' : 'primary'
    },
    {
      name: 'NAO/AO/AAO',
      status: '遥相关',
      region: '美国 / 欧洲 / 阿根廷',
      tagType: 'info'
    },
    {
      name: 'AMO',
      status: pdoDiag.value?.amoPhase === 'Warm'
        ? '暖相位'
        : pdoDiag.value?.amoPhase === 'Cold'
          ? '冷相位'
          : '无数据',
      region: '美国东部 / 巴西东北部（十年尺度）',
      tagType: pdoDiag.value?.amoPhase === 'Warm' ? 'warning' : 'info'
    },
    {
      name: 'MJO',
      status: mjoDiag.value?.isActive
        ? `相位${mjoDiag.value.currentPhase} 活跃`
        : '弱MJO',
      region: '澳洲北部 / 印尼 / 南美（30-60天脉冲）',
      tagType: mjoDiag.value?.isActive ? 'warning' : 'info'
    }
  ])
</script>

<style scoped lang="scss">
  .cgv2-climate-impact {
    padding: 12px 16px;
    margin-bottom: 4px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .cgv2-climate-impact__title {
    margin-bottom: 8px;
    font-size: 14px;
    font-weight: 600;
    color: var(--primary-text);
  }

  .cgv2-climate-impact__grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 8px 16px;
  }

  .cgv2-climate-impact__item {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 13px;
  }

  .cgv2-climate-impact__status {
    flex-shrink: 0;
    font-weight: 600;
    color: var(--text-primary);
  }

  .cgv2-climate-impact__region {
    color: var(--text-secondary);
    margin-left: auto;
  }
</style>
