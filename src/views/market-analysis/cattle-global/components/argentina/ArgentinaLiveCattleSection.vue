<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 1. C1: 公牛价 Novillos ARS+USD 双轴（带月份筛选） -->
    <ChartTableCard
      v-if="c1Option"
      title="公牛价 Novillos"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }"
      :option="c1Option"
      height="380px"
    >
      <template #actions>
        <el-date-picker
          v-model="cantoFilter"
          type="monthrange"
          size="small"
          range-separator="至"
          start-placeholder="开始月份"
          end-placeholder="结束月份"
          format="YYYY-MM"
          value-format="YYYY-MM"
          :clearable="true"
          style="width: 240px"
        />
      </template>
    </ChartTableCard>

    <!-- 2. B8b: 分品类活牛价格 -->
    <ChartTableCard
      v-if="b8bCattlePriceOption"
      title="分品类活牛价格"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'ARS/kg' }"
      :option="b8bCattlePriceOption"
      height="380px"
    />

    <!-- 3. C3: 活体价格 — 按重量/产地/国际参照 三种视图 -->
    <ChartTableCard
      v-if="c3Option"
      :title="c3Title"
      :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重)' }"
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
      :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重参考)' }"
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

    <!-- 5. B8a: IGMAG 价格指数 -->
    <ChartTableCard
      v-if="b8aIgmagOption"
      title="价格指数（IGMAG）"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '指数' }"
      :option="b8aIgmagOption"
      height="380px"
    />

    <!-- 6. C5: 南共市牛价对比 -->
    <ChartTableCard
      v-if="c5Option"
      title="南共市牛价对比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
      :option="c5Option"
      height="380px"
    />

    <!-- 7. C6: 国际牛价对比 -->
    <ChartTableCard
      v-if="c6Option"
      title="国际牛价对比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
      :option="c6Option"
      height="380px"
    />

    <!-- ═══ MAG 专区 ═══ -->
    <!-- MAG-1: KPI 卡片行：当日总头数/总金额/INMAG/IGMAG -->
    <div v-if="magKpiCards.length" class="mag-kpi-row">
      <div v-for="kpi in magKpiCards" :key="kpi.label" class="mag-kpi-card">
        <div class="mag-kpi-card__label">{{ kpi.label }}</div>
        <div class="mag-kpi-card__value">{{ kpi.value }}</div>
        <div v-if="kpi.sub" class="mag-kpi-card__sub">{{ kpi.sub }}</div>
      </div>
    </div>

    <!-- MAG-2: 6大品类均价柱状图 -->
    <ChartTableCard
      v-if="magCategoriaOption"
      title="MAG 6大品类均价 (ARS/kg)"
      :meta="{ frequency: '日度', source: 'MAG', unit: 'ARS/kg' }"
      :option="magCategoriaOption"
      height="380px"
    />

    <!-- MAG-3: 牛只流动堆积柱状图 -->
    <ChartTableCard
      v-if="magMovimientosOption"
      title="MAG 牛只日度流动"
      :meta="{ frequency: '日度', source: 'MAG', unit: '头' }"
      :option="magMovimientosOption"
      height="380px"
    />

    <!-- MAG-4: 省份入场分布饼图 -->
    <ChartTableCard
      v-if="magProvinciaOption"
      title="MAG 省份入场分布"
      :meta="{ frequency: '日度', source: 'MAG', unit: '头' }"
      :option="magProvinciaOption"
      height="380px"
    />

    <!-- ═══ MAG 新增 5 图表 ═══ -->
    <!-- MAG-5: mag_precios_ruca 各品类日均价 -->
    <ChartTableCard
      v-if="magRucaOption"
      title="MAG RUCA 各品类日均价"
      :meta="{ frequency: '日度', source: 'MAG', unit: 'ARS/kg' }"
      :option="magRucaOption"
      height="420px"
    />

    <!-- MAG-6a: mag_analitico_precios 加权均价 -->
    <ChartTableCard
      v-if="magAnaliticoPriceOption"
      title="MAG 逐笔加权均价（按 kgs 加权）"
      :meta="{ frequency: '日度', source: 'MAG', unit: 'ARS/kg' }"
      :option="magAnaliticoPriceOption"
      height="420px"
    />

    <!-- MAG-6b: mag_analitico_precios 日成交量 -->
    <ChartTableCard
      v-if="magAnaliticoVolumeOption"
      title="MAG 逐笔日成交量（按品类）"
      :meta="{ frequency: '日度', source: 'MAG', unit: '头' }"
      :option="magAnaliticoVolumeOption"
      height="420px"
    />

    <!-- MAG-7: mag_arrendamientos 牧场租赁指数 -->
    <ChartTableCard
      v-if="magArrendamientosOption"
      title="MAG 牧场租赁指数"
      :meta="{ frequency: '日度', source: 'MAG', unit: '指数' }"
      :option="magArrendamientosOption"
      height="380px"
    />

    <!-- MAG-8: mag_novillitos_401 小阉牛日均价 -->
    <ChartTableCard
      v-if="magNovillitos401Option"
      title="MAG 小阉牛 401-420kg 日均价"
      :meta="{ frequency: '日度', source: 'MAG', unit: 'ARS/kg' }"
      :option="magNovillitos401Option"
      height="380px"
    />

    <!-- MAG-9: mag_resumen_precios 当日快照 KPI -->
    <div v-if="magResumenSnapshotKpis.length" class="mag-snapshot-section">
      <div class="mag-snapshot-title">MAG 当日价格快照（按品类×品种×体重段）</div>
      <div class="mag-snapshot-grid">
        <div v-for="(kpi, idx) in magResumenSnapshotKpis" :key="idx" class="mag-snapshot-card">
          <div class="mag-snapshot-card__header">
            <span class="mag-snapshot-card__cat">{{ kpi.categoria }}</span>
            <span v-if="kpi.raza" class="mag-snapshot-card__raza">{{ kpi.raza }}</span>
            <span v-if="kpi.cotas" class="mag-snapshot-card__cotas">{{ kpi.cotas }}</span>
          </div>
          <div class="mag-snapshot-card__body">
            <div class="mag-snapshot-card__item">
              <span class="mag-snapshot-card__label">均价</span>
              <span class="mag-snapshot-card__value">{{
                kpi.precio ? kpi.precio.toLocaleString('en-US') : '-'
              }}</span>
              <span class="mag-snapshot-card__unit">ARS/kg</span>
            </div>
            <div class="mag-snapshot-card__item">
              <span class="mag-snapshot-card__label">头数</span>
              <span class="mag-snapshot-card__value">{{
                kpi.cabezas ? kpi.cabezas.toLocaleString('en-US') : '-'
              }}</span>
            </div>
            <div class="mag-snapshot-card__item">
              <span class="mag-snapshot-card__label">总重</span>
              <span class="mag-snapshot-card__value">{{
                kpi.kgs ? kpi.kgs.toLocaleString('en-US') : '-'
              }}</span>
              <span class="mag-snapshot-card__unit">kg</span>
            </div>
          </div>
        </div>
      </div>
    </div>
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
    cantoFilter,
    c2SelectedSeries,
    c2AvailableSeries,
    c2ViewMode,
    c3Tab,
    c3ViewMode,
    c3SelectedSeries,
    c3AvailableSeries,
    c1Option,
    b8bCattlePriceOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option,
    magKpiCards,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magRucaOption,
    magAnaliticoPriceOption,
    magAnaliticoVolumeOption,
    magArrendamientosOption,
    magNovillitos401Option,
    magResumenSnapshotKpis,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  } = useArgentinaLiveCattleCharts(() => props.data)
</script>

<style scoped>
  .mag-kpi-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    grid-column: 1 / -1;
    gap: 12px;
    margin-bottom: 4px;
  }

  .mag-kpi-card {
    padding: 16px;
    text-align: center;
    background: var(--glass-card-bg, rgb(255 255 255 / 6%));
    border: 1px solid var(--glass-card-border, rgb(255 255 255 / 10%));
    border-radius: 8px;
  }

  .mag-kpi-card__label {
    margin-bottom: 4px;
    font-size: 12px;
    color: var(--text-secondary);
  }

  .mag-kpi-card__value {
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary);
  }

  .mag-kpi-card__sub {
    margin-top: 2px;
    font-size: 11px;
    color: var(--text-muted);
  }

  @media (width <= 1023.98px) {
    .mag-kpi-row {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  /* ── MAG 快照卡片 ── */
  .mag-snapshot-section {
    grid-column: 1 / -1;
    margin-bottom: 4px;
  }

  .mag-snapshot-title {
    padding-left: 4px;
    margin-bottom: 12px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .mag-snapshot-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 10px;
  }

  .mag-snapshot-card {
    padding: 12px 14px;
    background: var(--glass-card-bg, rgb(255 255 255 / 6%));
    border: 1px solid var(--glass-card-border, rgb(255 255 255 / 10%));
    border-radius: 8px;
  }

  .mag-snapshot-card__header {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
    padding-bottom: 6px;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--glass-card-border, rgb(255 255 255 / 8%));
  }

  .mag-snapshot-card__cat {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .mag-snapshot-card__raza,
  .mag-snapshot-card__cotas {
    padding: 1px 6px;
    font-size: 10px;
    color: var(--text-muted);
    background: rgb(255 255 255 / 5%);
    border-radius: 3px;
  }

  .mag-snapshot-card__body {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .mag-snapshot-card__item {
    display: flex;
    gap: 6px;
    align-items: center;
  }

  .mag-snapshot-card__label {
    min-width: 32px;
    font-size: 11px;
    color: var(--text-muted);
  }

  .mag-snapshot-card__value {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .mag-snapshot-card__unit {
    font-size: 10px;
    color: var(--text-muted);
  }
</style>
