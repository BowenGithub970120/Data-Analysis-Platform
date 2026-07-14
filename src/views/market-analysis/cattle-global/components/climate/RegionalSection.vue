<template>
  <ChainSection
    chain="regional"
    title="区域冲击 — 牧区影响判断"
    :count="7"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 区域信号综合判断 -->
    <el-card class="regional-section__diagnosis-card" shadow="hover">
      <div class="regional-section__diagnosis-header">
        <span class="regional-section__diagnosis-title">📋 区域信号综合判断</span>
      </div>
      <div class="regional-section__diagnosis-body">
        <p v-for="(line, idx) in regionalJudgment" :key="idx" class="regional-section__diagnosis-line">{{ line }}</p>
        <p v-if="regionalJudgment.length === 0" class="regional-section__diagnosis-empty">暂无足够数据进行综合判断</p>
      </div>
    </el-card>
    <!-- C2 AO/AAO 北极/南极振荡（双折线） -->
    <ChartTableCard
      title="AO / AAO 北极/南极振荡"
      :option="aoAaoOption"
      :meta="CLIMATE_META.aoAao"
      :latest-value="latestAoAao"
      height="320px"
    />
    <!-- C3 NAO 北大西洋振荡 -->
    <ChartTableCard
      title="NAO 北大西洋振荡"
      :option="naoOption"
      :meta="CLIMATE_META.nao"
      :latest-value="latestNao"
      height="320px"
    />
    <!-- C4 EA/WR 东大西洋-西俄罗斯模式 -->
    <ChartTableCard
      title="EA/WR 东大西洋-西俄罗斯模式"
      :option="eaWrOption"
      :meta="CLIMATE_META.eaWr"
      :latest-value="latestEaWr"
      height="320px"
    />
    <!-- C5 遥相关 PNA/WP/EPNP（多折线） -->
    <ChartTableCard
      title="北半球遥相关"
      :option="teleconnOption"
      :meta="CLIMATE_META.teleconn"
      :latest-value="latestTeleconn"
      height="320px"
    />
    <!-- C6 大西洋SST（异常值多折线） -->
    <ChartTableCard
      title="大西洋SST异常"
      :option="atlSstOption"
      :meta="CLIMATE_META.atlSst"
      :latest-value="latestAtlSst"
      height="320px"
    />
    <!-- C7 TNA/TSA 大西洋热带异常（双折线） -->
    <ChartTableCard
      title="大西洋热带异常"
      :option="tnaTsaOption"
      :meta="CLIMATE_META.tnaTsa"
      :latest-value="latestTnaTsa"
      height="320px"
    />
    <!-- C8 TNI 热带尼诺指数 -->
    <ChartTableCard
      title="TNI 热带尼诺指数"
      :option="tniOption"
      :meta="CLIMATE_META.tni"
      :latest-value="latestTni"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * RegionalSection — 区域冲击信号（哪个牧区受影响）
   * 7 张图：AO-AAO/NAO/EA-WR/遥相关/大西洋SST/TNA-TSA/TNI
   */
  defineOptions({ name: 'RegionalSection' })

  import { computed } from 'vue'
  import {
    buildAreaChart,
    buildDualLineChart,
    buildMultiLineChart
  } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  /** 综合判断：从 IOD/AO/NAO/EAWR 最新值生成牧区影响判断 */
  const regionalJudgment = computed<string[]>(() => {
    const judgments: string[] = []

    const iodArr = props.data.iod ?? []
    const aoAaoArr = props.data.aoAao ?? []
    const naoArr = props.data.nao ?? []

    const latestIod = iodArr.length > 0 ? iodArr[iodArr.length - 1].value : null
    const latestAo = aoAaoArr.length > 0 ? aoAaoArr[aoAaoArr.length - 1].ao : null
    const latestNao = naoArr.length > 0 ? naoArr[naoArr.length - 1].value : null

    // IOD + AO 组合判断
    if (latestIod != null && latestAo != null) {
      if (latestIod >= 0.4 && latestAo < 0) {
        judgments.push(`IOD 正相位（+${latestIod.toFixed(2)}）叠加 AO 负相位（${latestAo.toFixed(2)}）→ 澳洲面临双重干旱风险，牧草生长受严重威胁。`)
      } else if (latestIod <= -0.4 && latestAo > 0) {
        judgments.push(`IOD 负相位（${latestIod.toFixed(2)}）叠加 AO 正相位（+${latestAo.toFixed(2)}）→ 澳洲降水偏多，牧草丰产条件有利。`)
      } else if (latestIod >= 0.4) {
        judgments.push(`IOD 正相位（+${latestIod.toFixed(2)}）→ 澳洲南部/东部干旱风险升高，需关注牧草生长状况。`)
      } else if (latestIod <= -0.4) {
        judgments.push(`IOD 负相位（${latestIod.toFixed(2)}）→ 澳洲降水偏多，牧区利好。`)
      }
    }

    // NAO 判断
    if (latestNao != null) {
      if (latestNao > 0) {
        judgments.push(`NAO 正相位（+${latestNao.toFixed(2)}）→ 美国东部暖冬，饲料成本压力减轻，欧洲牧草生长季延长。`)
      } else {
        judgments.push(`NAO 负相位（${latestNao.toFixed(2)}）→ 美国东部冷冬风险，饲料成本可能上升，需关注越冬牧草。`)
      }
    }

    return judgments
  })

  const latestAoAao = computed(() => {
    const arr = props.data.aoAao
    return arr?.length ? arr[arr.length - 1].ao : null
  })
  const latestNao = computed(() => {
    const arr = props.data.nao
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestEaWr = computed(() => {
    const arr = props.data.eaWr
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestTeleconn = computed(() => {
    const arr = props.data.teleconn
    return arr?.length ? arr[arr.length - 1].pna : null
  })
  const latestAtlSst = computed(() => {
    const arr = props.data.atlSst
    return arr?.length ? arr[arr.length - 1].tropAnom : null
  })
  const latestTnaTsa = computed(() => {
    const arr = props.data.tnaTsa
    return arr?.length ? arr[arr.length - 1].tna : null
  })
  const latestTni = computed(() => {
    const arr = props.data.tni
    return arr?.length ? arr[arr.length - 1].value : null
  })

  // C2 AO/AAO
  const aoAaoOption = computed(() => {
    const aoSeries = props.data.aoAao.map((p) => ({ date: p.date, value: p.ao }))
    const aaoSeries = props.data.aoAao.map((p) => ({ date: p.date, value: p.aao }))
    return buildDualLineChart(
      { name: 'AO 北极振荡', data: aoSeries },
      { name: 'AAO 南极振荡', data: aaoSeries },
      '#3b82f6',
      '#f97316',
      CLIMATE_META.aoAao
    )
  })

  // C3 NAO
  const naoOption = computed(() =>
    buildAreaChart(props.data.nao, 'NAO 指数', '#10b981', CLIMATE_META.nao)
  )

  // C4 EA/WR
  const eaWrOption = computed(() =>
    buildAreaChart(props.data.eaWr, 'EA/WR 指数', '#eab308', CLIMATE_META.eaWr)
  )

  // C5 遥相关
  const teleconnOption = computed(() => {
    const series = [
      {
        name: 'PNA 太平洋-北美',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.pna })),
        unit: '指数'
      },
      {
        name: 'WP 西太平洋',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.wp })),
        unit: '指数'
      },
      {
        name: 'EPNP 东太平洋-北美',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.epnp })),
        unit: '指数'
      }
    ]
    return buildMultiLineChart(series, '北半球遥相关模式', CLIMATE_META.teleconn)
  })

  // C6 大西洋SST（异常值）
  const atlSstOption = computed(() => {
    const series = [
      {
        name: '北大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.natlAnom })),
        unit: '℃'
      },
      {
        name: '南大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.satlAnom })),
        unit: '℃'
      },
      {
        name: '热带大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.tropAnom })),
        unit: '℃'
      }
    ]
    return buildMultiLineChart(series, '大西洋SST异常 (℃)', CLIMATE_META.atlSst)
  })

  // C7 TNA/TSA
  const tnaTsaOption = computed(() => {
    const tnaSeries = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tna }))
    const tsaSeries = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tsa }))
    return buildDualLineChart(
      { name: 'TNA 北大西洋热带', data: tnaSeries },
      { name: 'TSA 南大西洋热带', data: tsaSeries },
      '#ef4444',
      '#f97316',
      CLIMATE_META.tnaTsa
    )
  })

  // C8 TNI
  const tniOption = computed(() =>
    buildAreaChart(props.data.tni, 'TNI 指数', '#a855f7', CLIMATE_META.tni)
  )
</script>

<style scoped>
.regional-section__diagnosis-card {
  margin-bottom: 16px;
  border-radius: 8px;
  background: var(--card-bg, rgba(255,255,255,0.04));
  border: 1px solid var(--border-color, rgba(255,255,255,0.06));
}
.regional-section__diagnosis-card :deep(.el-card__body) {
  padding: 12px 16px;
}
.regional-section__diagnosis-header {
  margin-bottom: 8px;
}
.regional-section__diagnosis-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--text-primary);
}
.regional-section__diagnosis-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.regional-section__diagnosis-line {
  margin: 0;
  font-size: 0.82rem;
  line-height: 1.5;
  color: var(--text-secondary);
  padding: 6px 10px;
  background: rgba(59, 130, 246, 0.04);
  border-left: 3px solid rgba(59, 130, 246, 0.3);
  border-radius: 0 4px 4px 0;
}
.regional-section__diagnosis-empty {
  margin: 0;
  font-size: 0.78rem;
  color: var(--text-muted);
  text-align: center;
  padding: 8px 0;
}
</style>
