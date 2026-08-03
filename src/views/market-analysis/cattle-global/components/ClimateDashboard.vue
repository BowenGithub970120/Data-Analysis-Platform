<!--
  ClimateDashboard — 气候 5 段仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + CLIMATE_CHAIN_SECTIONS 配置。
  impact 插槽：渲染"影响传导速查卡"（气候对牧业的影响）。
  Monitor 段 defaultOpen=false（既有行为）。

  重构后 5 段（A/B/C/D/E）由配置数组声明，新增/删除/重排只改 1 个常量。
-->
<template>
  <div class="climate-dashboard">
    <ChainNavBar :sections="CLIMATE_CHAIN_SECTIONS" />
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
      <!-- 气候信号速查卡 — 透过 #impact 插槽注入（BaseDashboard 在 sections 之前渲染） -->
      <template #impact>
        <div class="cgv2-climate-impact">
          <div class="cgv2-climate-impact__title">🌐 气候信号速查</div>
          <div class="cgv2-climate-impact__grid">
            <div v-for="item in signalItems" :key="item.name" class="cgv2-climate-impact__item">
              <el-tag :type="item.tagType" size="small" effect="dark">{{ item.name }}</el-tag>
              <span class="cgv2-climate-impact__status">{{ item.status }}</span>
              <span class="cgv2-climate-impact__desc">{{ item.description }}</span>
            </div>
          </div>
        </div>
      </template>
    </BaseDashboard>
  </div>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard — 气候 6 段仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + CLIMATE_CHAIN_SECTIONS 接管。
   * 影响传导速查卡 透过 #impact 插槽注入。
   * 6 段默认状态：overview/tropical/decadal/teleconnection=展开，monitor/analog=折叠。
   */
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { CLIMATE_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import {
    computeEnsoDiagnosis,
    computeIodDiagnosis,
    computePdoAmoDiagnosis,
    computeMjoDiagnosis
  } from '@/utils/cattle-global/climate-aggregator'
  import type { ClimateData } from '@/types/cattle-global'

  defineOptions({ name: 'ClimateDashboard' })

  const props = defineProps<{
    data: ClimateData | null
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  const ensoDiag = computed(() => computeEnsoDiagnosis(props.data as ClimateData))
  const iodDiag = computed(() => computeIodDiagnosis(props.data as ClimateData))
  const pdoDiag = computed(() => computePdoAmoDiagnosis(props.data as ClimateData))
  const mjoDiag = computed(() => computeMjoDiagnosis(props.data as ClimateData))

  interface SignalItem {
    name: string
    status: string
    description: string
    tagType: 'danger' | 'warning' | 'primary' | 'info' | 'success'
  }

  const signalItems = computed<SignalItem[]>(() => {
    const ensoPhase = ensoDiag.value?.phase
    const iodPhase = iodDiag.value?.phase
    const pdoPhase = pdoDiag.value?.pdoPhase
    const amoPhase = pdoDiag.value?.amoPhase
    const mjoActive = mjoDiag.value?.isActive
    const mjoCurrPhase = mjoDiag.value?.currentPhase

    return [
      {
        name: 'ENSO 厄尔尼诺-南方涛动',
        status: ensoPhase === 'El Niño' ? '厄尔尼诺' : ensoPhase === 'La Niña' ? '拉尼娜' : '中性',
        description:
          ensoPhase === 'El Niño'
            ? '热带中东太平洋偏暖，Walker环流减弱'
            : ensoPhase === 'La Niña'
              ? '热带中东太平洋偏冷，Walker环流增强'
              : 'ENSO中性状态，无显著异常',
        tagType: ensoPhase === 'El Niño' ? 'danger' : ensoPhase === 'La Niña' ? 'primary' : 'info'
      },
      {
        name: 'IOD 印度洋偶极子',
        status:
          iodPhase === 'Positive IOD'
            ? '正相位'
            : iodPhase === 'Negative IOD'
              ? '负相位'
              : iodPhase === 'Off-Season'
                ? '休眠期'
                : '中性',
        description:
          iodPhase === 'Positive IOD'
            ? '印度洋西部偏暖，东非降水偏多，印尼-澳洲降水偏少'
            : iodPhase === 'Negative IOD'
              ? '印度洋东部偏暖，印尼-澳洲降水偏多'
              : iodPhase === 'Off-Season'
                ? '5-11月为IOD活跃季，当前为休眠期'
                : '印度洋偶极子中性',
        tagType:
          iodPhase === 'Positive IOD' ? 'warning' : iodPhase === 'Negative IOD' ? 'primary' : 'info'
      },
      {
        name: 'PDO/AMO 年代际涛动',
        status:
          pdoPhase && amoPhase
            ? `${pdoPhase === 'Positive' ? '+' : '−'}PDO / ${amoPhase === 'Warm' ? '暖' : '冷'}AMO`
            : '无数据',
        description: pdoDiag.value?.combinedSignal || '年代际信号待计算',
        tagType: pdoPhase === 'Positive' ? 'danger' : 'primary'
      },
      {
        name: 'MJO 热带季节内振荡',
        status: mjoActive ? `相位${mjoCurrPhase} 活跃` : '弱MJO',
        description: mjoActive
          ? `热带对流活跃，30-60天脉冲扰动`
          : 'MJO信号偏弱，热带对流无明显组织化传播',
        tagType: mjoActive ? 'warning' : 'info'
      }
    ]
  })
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

  .cgv2-climate-impact__desc {
    margin-left: auto;
    color: var(--text-secondary);
    text-align: right;
  }
</style>
