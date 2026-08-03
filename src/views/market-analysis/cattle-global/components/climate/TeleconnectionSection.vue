<template>
  <ChainSection
    chain="teleconnection"
    title="遥相关传导 — 大气桥接"
    :count="6"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 遥相关综合判断卡片 -->
    <el-card class="teleconnection-section__diagnosis-card" shadow="hover">
      <div class="teleconnection-section__diagnosis-header">
        <span class="teleconnection-section__diagnosis-title">🔗 遥相关综合判断</span>
      </div>
      <div class="teleconnection-section__diagnosis-body">
        <p class="teleconnection-section__diagnosis-summary">{{ teleconnDiag?.summary }}</p>
        <div v-if="teleconnDiag" class="teleconnection-section__signal-grid">
          <div
            v-for="sig in teleconnDiag.signals"
            :key="sig.name"
            class="teleconnection-section__signal-item"
          >
            <span class="teleconnection-section__signal-name">{{ sig.name }}</span>
            <el-tag
              :type="
                sig.phase === 'Positive' ? 'warning' : sig.phase === 'Negative' ? 'info' : 'primary'
              "
              size="small"
            >
              {{
                sig.phase === 'Positive' ? '正相位' : sig.phase === 'Negative' ? '负相位' : '中性'
              }}
              ({{ sig.value > 0 ? '+' : '' }}{{ sig.value.toFixed(2) }})
            </el-tag>
            <span class="teleconnection-section__signal-effect">{{ sig.climateEffect }}</span>
          </div>
        </div>
      </div>
    </el-card>

    <!-- AO/AAO 北极/南极振荡 -->
    <ChartTableCard
      title="AO / AAO 北极/南极振荡"
      :option="aoAaoOption"
      :meta="CLIMATE_META.aoAao"
      :latest-value="latestAoAao"
      height="320px"
    />
    <!-- NAO 北大西洋振荡 -->
    <ChartTableCard
      title="NAO 北大西洋振荡"
      :option="naoOption"
      :meta="CLIMATE_META.nao"
      :latest-value="latestNao"
      height="320px"
    />
    <!-- EA/WR 东大西洋-西俄罗斯模式 -->
    <ChartTableCard
      title="EA/WR 东大西洋-西俄罗斯模式"
      :option="eaWrOption"
      :meta="CLIMATE_META.eaWr"
      :latest-value="latestEaWr"
      height="320px"
    />
    <!-- 北半球遥相关 PNA/WP/EPNP -->
    <ChartTableCard
      title="北半球遥相关"
      :option="teleconnOption"
      :meta="CLIMATE_META.teleconn"
      :latest-value="latestTeleconn"
      height="320px"
    />
    <!-- QBO 准两年振荡 -->
    <ChartTableCard
      title="QBO 准两年振荡"
      :option="qboOption"
      :meta="CLIMATE_META.qbo"
      :latest-value="latestQbo"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * TeleconnectionSection — 遥相关传导诊断（AO/NAO/EAWR/PNA/QBO）
   * 1 张综合判断卡 + 5 张图
   */
  defineOptions({ name: 'TeleconnectionSection' })

  import { computed } from 'vue'
  import {
    buildAreaChart,
    buildDualLineChart,
    buildMultiLineChart
  } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import { computeTeleconnectionDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── 遥相关综合诊断 ──
  const teleconnDiag = computed(() => {
    if (!props.data) return null
    return computeTeleconnectionDiagnosis(props.data)
  })

  // ── 最新值 ──
  const latestAoAao = computed(() => {
    const a = props.data.aoAao
    return a?.length ? a[a.length - 1].ao : null
  })
  const maxDateItem = <T extends { date: string }>(arr?: T[]): T | null =>
    arr?.length ? arr.reduce((a, b) => (a.date > b.date ? a : b)) : null

  const latestNao = computed(() => maxDateItem(props.data.nao)?.value ?? null)
  const latestEaWr = computed(() => maxDateItem(props.data.eaWr)?.value ?? null)
  const latestTeleconn = computed(() => {
    const a = props.data.teleconn
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).pna : null
  })

  // ── 图表 options ──
  const aoAaoOption = computed(() => {
    const ao = props.data.aoAao.map((p) => ({ date: p.date, value: p.ao }))
    const aao = props.data.aoAao.map((p) => ({ date: p.date, value: p.aao }))
    return buildDualLineChart(
      { name: '北极振荡 (AO)', data: ao },
      { name: '南极振荡 (AAO)', data: aao },
      '#3b82f6',
      '#f97316',
      CLIMATE_META.aoAao
    )
  })
  const naoOption = computed(() =>
    buildAreaChart(props.data.nao, 'NAO 指数', '#10b981', CLIMATE_META.nao)
  )
  const eaWrOption = computed(() =>
    buildAreaChart(props.data.eaWr, 'EA/WR 指数', '#eab308', CLIMATE_META.eaWr)
  )
  const teleconnOption = computed(() => {
    const series = [
      {
        name: '太平洋-北美 (PNA)',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.pna })),
        unit: '指数'
      },
      {
        name: '西太平洋 (WP)',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.wp })),
        unit: '指数'
      },
      {
        name: '东太平洋-北美 (EPNP)',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.epnp })),
        unit: '指数'
      }
    ]
    return buildMultiLineChart(series, '北半球遥相关模式', CLIMATE_META.teleconn)
  })

  // ── QBO 准两年振荡 ──
  const latestQbo = computed(() => {
    const a = props.data.qbo
    return a?.length ? a[a.length - 1].qbo30 : null
  })
  const qboOption = computed(() => {
    const series = [
      {
        name: 'QBO 30百帕',
        data: props.data.qbo.map((p) => ({ date: p.date, value: p.qbo30 })),
        unit: 'm/s'
      },
      {
        name: 'QBO 50百帕',
        data: props.data.qbo.map((p) => ({ date: p.date, value: p.qbo50 })),
        unit: 'm/s'
      }
    ]
    return buildMultiLineChart(series, 'QBO 准两年振荡', CLIMATE_META.qbo)
  })
</script>

<style scoped>
  .teleconnection-section__diagnosis-card {
    margin-bottom: 16px;
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 8px;
  }

  .teleconnection-section__diagnosis-card :deep(.el-card__body) {
    padding: 12px 16px;
  }

  .teleconnection-section__diagnosis-header {
    margin-bottom: 8px;
  }

  .teleconnection-section__diagnosis-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .teleconnection-section__diagnosis-summary {
    margin: 0 0 10px;
    font-size: 0.84rem;
    line-height: 1.6;
    color: var(--text-secondary);
  }

  .teleconnection-section__signal-grid {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .teleconnection-section__signal-item {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 6px 10px;
    background: rgb(59 130 246 / 4%);
    border-left: 3px solid rgb(59 130 246 / 30%);
    border-radius: 0 4px 4px 0;
  }

  .teleconnection-section__signal-name {
    min-width: 50px;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .teleconnection-section__signal-effect {
    margin-left: auto;
    font-size: 0.75rem;
    color: var(--text-muted);
  }
</style>
