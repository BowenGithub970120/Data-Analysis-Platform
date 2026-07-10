<!--
  ClimateDashboard — 气候数据仪表盘（重构版）

  4 状态通过 BaseDashboard 统一渲染；
  速查卡通过 #impact 插槽；
  5 个 ChainSection 由 5 个子组件分别管理展开状态（Monitor 默认折叠）。
-->
<template>
  <BaseDashboard
    :data="displayData"
    :loading="loading"
    :error="error"
    :skeleton-rows="4"
    empty-title="暂无气候数据"
    empty-description=""
    @retry="$emit('retry')"
  >
    <template #impact>
      <div class="climate-dashboard__impact">
        <div class="climate-dashboard__impact-title">气候信号 → 牧区影响 速查</div>
        <div class="climate-dashboard__impact-grid">
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">ENSO</span>
            <span class="climate-dashboard__impact-region">巴西南部 / 阿根廷 / 澳洲东部</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">IOD</span>
            <span class="climate-dashboard__impact-region">澳洲全境 / 东非</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">PDO</span>
            <span class="climate-dashboard__impact-region">ENSO 放大/衰减</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">NAO / AO / AAO</span>
            <span class="climate-dashboard__impact-region">美国 / 欧洲 / 阿根廷</span>
          </div>
        </div>
      </div>
    </template>

    <template #default>
      <EnsoSection v-model:open="openEnso" :data="props.data" />
      <AmplifierSection v-model:open="openAmplifier" :data="props.data" />
      <RegionalSection v-model:open="openRegional" :data="props.data" />
      <BackgroundSection v-model:open="openBackground" :data="props.data" />
      <MonitorSection v-model:open="openMonitor" :data="props.data" />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard — 气候数据仪表盘（重构版）
   *
   * 4 状态 + 重试已上提至 DashboardForTab；本组件只负责内容渲染。
   * 速查卡通过 BaseDashboard #impact 插槽渲染。
   * 5 个 ChainSection 由 5 个子组件分别管理展开状态（A-D 默认展开，E 默认折叠）。
   */
  import { ref, computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import EnsoSection from './climate/EnsoSection.vue'
  import AmplifierSection from './climate/AmplifierSection.vue'
  import RegionalSection from './climate/RegionalSection.vue'
  import BackgroundSection from './climate/BackgroundSection.vue'
  import MonitorSection from './climate/MonitorSection.vue'

  defineOptions({ name: 'ClimateDashboard' })

  const props = defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // ── 是否有数据（任一关键数组非空） ──
  const hasData = computed(() => {
    if (!props.data) return false
    return (
      (props.data.oni?.length ?? 0) > 0 ||
      (props.data.soi?.length ?? 0) > 0 ||
      (props.data.pdo?.length ?? 0) > 0 ||
      (props.data.gistempMonthly?.length ?? 0) > 0
    )
  })

  // 当 hasData 为 false 时，让 BaseDashboard 走空态
  const displayData = computed(() => (hasData.value ? props.data : null))

  // ── 默认展开策略（A-D 展开，E 折叠） ──
  const openEnso = ref(true)
  const openAmplifier = ref(true)
  const openRegional = ref(true)
  const openBackground = ref(true)
  const openMonitor = ref(false)
</script>

<style scoped lang="scss">
  .climate-dashboard__impact {
    padding: 12px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-left: 3px solid var(--art-primary, #5b8def);
    border-radius: var(--radius-md);
  }

  .climate-dashboard__impact-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .climate-dashboard__impact-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 6px 12px;

    @media (width <= 767.98px) {
      grid-template-columns: 1fr;
    }
  }

  .climate-dashboard__impact-item {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 12px;
  }

  .climate-dashboard__impact-signal {
    min-width: 60px;
    font-weight: 600;
    color: var(--art-primary, #5b8def);
  }

  .climate-dashboard__impact-region {
    color: var(--text-secondary);
  }
</style>
