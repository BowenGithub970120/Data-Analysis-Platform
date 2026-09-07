<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 1. C1: 公牛价 Novillos ARS+USD 双轴 -->
    <ChartTableCard
      v-if="c1Option"
      title="公牛价 Novillos"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg / USD/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="c1Option"
      height="380px"
    />

    <!-- 2. B8b: 分品类活牛价格 -->
    <ChartTableCard
      v-if="b8bCattlePriceOption"
      title="分品类活牛价格"
      :meta="{
        frequency: '年度',
        source: 'MAGyP',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天',
        note: '历史数据，截至 2026-06，MAGyP 已停更此序列（magyp_monthly_summary）'
      }"
      :option="b8bCattlePriceOption"
      height="380px"
    />

    <!-- 2b. magyp_cattle_price: 犊牛+轻型牛价格 -->
    <ChartTableCard
      v-if="cattlePriceOption"
      title="犊牛与轻型牛活重价格"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天',
        note: '历史数据，截至 2026-05，MAGyP 已停更此序列（magyp_cattle_price）'
      }"
      :option="cattlePriceOption"
      height="380px"
    />

    <!-- MAG-9: mag_resumen_precios 日度品类价格汇总 -->
    <ChartTableCard
      v-if="resumenPreciosOption"
      title="日度品类价格汇总"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="resumenPreciosOption"
      height="380px"
    />

    <!-- 3. C3: 活体价格 — 按重量/产地/国际参照 三种视图 -->
    <ChartTableCard
      v-if="c3Option"
      :title="c3Title"
      :meta="{
        frequency: '日度',
        source: 'IPCVA',
        unit: 'ARS/kg (活重)',
        updateFrequency: '每日（交易日），滞后1天',
        note: 'IPCVA 活体饼价表 ipcva_precios_pie：DB 现有 1116 行（截至最新交易日），按重量/产地/国际参照三视图展示'
      }"
      :option="c3Option"
      height="380px"
    >
      <template #actions>
        <el-radio-group v-model="c3Tab" size="small">
          <el-radio-button value="weight">按重量</el-radio-button>
          <el-radio-button value="origin">按产地</el-radio-button>
          <el-radio-button value="intl">国际参照</el-radio-button>
        </el-radio-group>
        <el-select
          v-if="c3Tab !== 'intl'"
          v-model="c3ViewMode"
          size="small"
          style="width: 120px; margin-left: 8px"
        >
          <el-option label="全部" value="all" />
          <el-option label="Top 10" value="top10" />
          <el-option label="自定义" value="custom" />
        </el-select>
        <el-select
          v-if="c3Tab !== 'intl' && c3ViewMode === 'custom'"
          v-model="c3SelectedSeries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择系列"
          style="width: 220px; margin-left: 8px"
        >
          <el-option
            v-for="s in c3AvailableSeries"
            :key="s"
            :label="PIE_LABELS[s] || s"
            :value="s"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 4. C2: 屠钩价格 -->
    <ChartTableCard
      v-if="c2Option"
      title="屠钩价格"
      :meta="{
        frequency: '日度',
        source: 'IPCVA',
        unit: 'ARS/kg (活重参考)',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="c2Option"
      height="380px"
    >
      <template #actions>
        <el-select v-model="c2ViewMode" size="small" style="width: 120px">
          <el-option label="全部" value="all" />
          <el-option label="Top 10" value="top10" />
          <el-option label="自定义" value="custom" />
        </el-select>
        <el-select
          v-if="c2ViewMode === 'custom'"
          v-model="c2SelectedSeries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择品类"
          style="width: 220px; margin-left: 8px"
        >
          <el-option
            v-for="s in c2AvailableSeries"
            :key="s"
            :label="GANCHO_LABELS[s] || s"
            :value="s"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 6. C5: 南共市牛价对比 -->
    <ChartTableCard
      v-if="c5Option"
      title="南共市牛价对比"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'USD/kg'
      }"
      :option="c5Option"
      height="380px"
    >
    </ChartTableCard>

    <!-- 7. C6: 国际牛价对比 -->
    <ChartTableCard
      v-if="c6Option"
      title="国际牛价对比"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'USD/kg'
      }"
      :option="c6Option"
      height="380px"
    >
    </ChartTableCard>

    <!-- ═══ MAG 专区 ═══ -->
    <!-- MAG-1a: 入场头数 + 总交易额 双轴折线图 -->
    <ChartTableCard
      v-if="mag1aOption"
      title="入场头数 + 总交易额"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: '头 / ARS',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="mag1aOption"
      height="380px"
    />

    <!-- IGMAG 价格指数（月度，magyp_monthly_summary） -->
    <ChartTableCard
      v-if="b8aIgmagOption"
      title="价格指数（IGMAG）"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: '指数',
        note: '历史数据，截至 2026-06，MAGyP 已停更此序列（magyp_monthly_summary）'
      }"
      :option="b8aIgmagOption"
      height="380px"
    />

    <!-- MAG-1b: INMAG vs IGMAG 双线折线图 -->
    <!-- INMAG = Índice Novillo Mercado Agroganadero (农业市场阉牛价格指数) -->
    <!-- IGMAG = Índice General Mercado Agroganadero (农业市场综合价格指数) -->
    <ChartTableCard
      v-if="mag1bOption"
      title="INMAG vs IGMAG 农业市场价格指数"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: '指数',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="mag1bOption"
      height="380px"
    />

    <!-- MAG-2: 6大品类均价柱状图 -->
    <ChartTableCard
      v-if="magCategoriaOption"
      title="6大品类均价 (ARS/kg)"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magCategoriaOption"
      height="380px"
    />

    <!-- MAG-3: 牛只流动堆积柱状图 -->
    <ChartTableCard
      v-if="magMovimientosOption"
      title="牛只日度流动"
      :meta="{
        frequency: '快照',
        source: 'MAG',
        unit: '头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magMovimientosOption"
      height="380px"
    />

    <!-- MAG-4: 省份入场分布饼图 -->
    <ChartTableCard
      v-if="magProvinciaOption"
      title="省份入场分布"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: '头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magProvinciaOption"
      height="380px"
    />

    <!-- MAG-4b: 按委托商入场趋势（堆积时间序列，支持绝对值/占比切换） -->
    <ChartTableCard
      v-if="magConsignatarioOption"
      :title="consignatarioMode === 'share' ? '按委托商入场分布占比' : '按委托商入场分布'"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: consignatarioMode === 'share' ? '%' : '头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magConsignatarioOption"
      height="420px"
    >
      <template #actions>
        <el-radio-group v-model="consignatarioMode" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- ═══ MAG 新增 5 图表 ═══ -->
    <!-- MAG-5: mag_precios_ruca 各品类日均价 -->
    <ChartTableCard
      v-if="magRucaOption"
      title="RUCA 各品类日均价"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magRucaOption"
      height="420px"
    >
      <template #actions>
        <el-radio-group v-model="rucaViewMode" size="small">
          <el-radio-button value="grouped">大类聚合</el-radio-button>
          <el-radio-button value="detail">子品类明细</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- MAG-6a: mag_analitico_precios 加权均价 -->
    <ChartTableCard
      v-if="magAnaliticoPriceOption"
      title="逐笔加权均价（按 kgs 加权）"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magAnaliticoPriceOption"
      height="420px"
    />

    <!-- MAG-6b: mag_analitico_precios 日成交量 -->
    <ChartTableCard
      v-if="magAnaliticoVolumeOption"
      title="逐笔日成交量（按品类）"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: '头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magAnaliticoVolumeOption"
      height="420px"
    />

    <!-- MAG-7: mag_arrendamientos 牧场租赁指数 -->
    <ChartTableCard
      v-if="magArrendamientosOption"
      title="牧场租赁指数"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: '指数',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magArrendamientosOption"
      height="380px"
    />

    <!-- MAG-8: mag_novillitos_401 小阉牛日均价 -->
    <ChartTableCard
      v-if="magNovillitos401Option"
      title="小阉牛 401-420kg 日均价"
      :meta="{
        frequency: '日度',
        source: 'MAG',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="magNovillitos401Option"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaLiveCattleSection' })

  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useArgentinaLiveCattleCharts } from '@/views/market-analysis/cattle-global/composables/use-argentina-live-cattle-charts'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const {
    c2SelectedSeries,
    c2AvailableSeries,
    c2ViewMode,
    c3Tab,
    c3ViewMode,
    c3SelectedSeries,
    c3AvailableSeries,
    consignatarioMode,
    c1Option,
    b8bCattlePriceOption,
    cattlePriceOption,
    resumenPreciosOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option,
    mag1aOption,
    mag1bOption,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magConsignatarioOption,
    magRucaOption,
    rucaViewMode,
    magAnaliticoPriceOption,
    magAnaliticoVolumeOption,
    magArrendamientosOption,
    magNovillitos401Option,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  } = useArgentinaLiveCattleCharts(() => props.data)
</script>

<style>
  /* ── 数据停更标注 ── */
  .data-stale-badge {
    display: inline-flex;
    gap: 3px;
    align-items: center;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
    line-height: 1.5;
    color: #b06d0f;
    white-space: nowrap;
    user-select: none;
    background: rgb(245 184 35 / 14%);
    border: 1px solid rgb(245 184 35 / 35%);
    border-radius: 4px;
  }
</style>
