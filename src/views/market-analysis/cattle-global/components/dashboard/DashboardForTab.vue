<!--
  DashboardForTab — 根据 outerTab 路由到对应 dashboard

  设计目标：index.vue 不需要知道有哪几个 dashboard、每个怎么连 store。
  本组件统一处理：
    - 根据 tab 选 dashboard
    - 从 store 读 data/loading/error
    - 监听 @retry → store.loadTabData(tab, { force: true })
-->
<template>
  <component
    :is="dashboardComponent"
    :data="data"
    :country-id="countryId"
    :loading="loading"
    :error="error"
    @retry="onRetry"
  />
</template>

<script setup lang="ts">
  /**
   * DashboardForTab — 路由到具体 dashboard
   *
   * 添加新 tab：
   *   1. 在 chain-sections / dashboard-loaders 注册 loader
   *   2. 在 DASHBOARD_MAP 加一项 { tab, component }
   *   3. index.vue 的 outerTabs 加一项
   * 无需修改本组件其他代码。
   */
  import { computed, type Component } from 'vue'
  import type { OuterTabName } from '@/types/cattle-global'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import { TAB_KEYS } from '../../constants'
  import BrazilDashboard from '../BrazilDashboard.vue'
  import ArgentinaDashboard from '../ArgentinaDashboard.vue'
  import USADashboard from '../USADashboard.vue'
  import CountryDashboard from '../CountryDashboard.vue'
  import ClimateDashboard from '../ClimateDashboard.vue'
  import GlobalDashboard from '../GlobalDashboard.vue'
  import PastureDashboard from '../PastureDashboard.vue'
  import ShippingDashboard from '../ShippingDashboard.vue'

  defineOptions({ name: 'DashboardForTab' })

  const props = defineProps<{
    tab: OuterTabName
  }>()

  // ── 路由表 ──
  // 注：CountryDashboard 已通用化，10 国（URU/CAN/AUS/NZL/EUR/MEX/PAR/IND/JPN/KOR/ZAF）都走它。
  // USA 独立为 USADashboard。Brazil/Argentina 各独立。
  const DASHBOARD_MAP: Record<string, Component> = {
    [TAB_KEYS.BRAZIL]: BrazilDashboard,
    [TAB_KEYS.ARGENTINA]: ArgentinaDashboard,
    [TAB_KEYS.URUGUAY]: CountryDashboard,
    [TAB_KEYS.USA]: USADashboard,
    [TAB_KEYS.CANADA]: CountryDashboard,
    [TAB_KEYS.AUSTRALIA]: CountryDashboard,
    [TAB_KEYS.NEW_ZEALAND]: CountryDashboard,
    [TAB_KEYS.EUROPE]: CountryDashboard,
    [TAB_KEYS.MEXICO]: CountryDashboard,
    [TAB_KEYS.PARAGUAY]: CountryDashboard,
    [TAB_KEYS.INDIA]: CountryDashboard,
    [TAB_KEYS.JAPAN]: CountryDashboard,
    [TAB_KEYS.KOREA]: CountryDashboard,
    [TAB_KEYS.SOUTH_AFRICA]: CountryDashboard,
    [TAB_KEYS.UK]: CountryDashboard,
    [TAB_KEYS.CLIMATE]: ClimateDashboard,
    [TAB_KEYS.GLOBAL]: GlobalDashboard,
    [TAB_KEYS.PASTURE]: PastureDashboard,
    [TAB_KEYS.SHIPPING]: ShippingDashboard
  }

  const dashboardComponent = computed(() => DASHBOARD_MAP[props.tab] || null)

  // ── 从 store 读取当前 tab 状态 ──
  const store = useCattleGlobalStore()
  const data = computed(() => store.dashboardData[props.tab] ?? null)
  const loading = computed(() => !!store.dashboardLoading[props.tab])
  const error = computed(() => store.dashboardError[props.tab] ?? null)

  // ── countryId 透传 ──
  // Brazil/Argentina tab 名即为 countryId；Country tabs 同理；Climate/Global 无 countryId。
  const countryId = computed<string | null>(() => {
    if (
      props.tab === TAB_KEYS.CLIMATE ||
      props.tab === TAB_KEYS.GLOBAL ||
      props.tab === TAB_KEYS.PASTURE ||
      props.tab === TAB_KEYS.SHIPPING
    )
      return null
    return props.tab
  })

  // ── 重试 ──
  function onRetry() {
    store.loadTabData(props.tab, { force: true })
  }
</script>
