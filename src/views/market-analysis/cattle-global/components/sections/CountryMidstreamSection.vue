<template>
  <div v-if="embedded" class="cgv2-cs-midstream">
    <template v-for="c in allCards" :key="c.k">
      <ChartTableCard
        v-if="c.has"
        :title="c.t"
        :option="c.o.value"
        :meta="c.m"
        :badge="c.badge"
        :loading="loading"
        :height="c.h"
        class="cgv2-cs-midstream__card"
      >
        <template v-if="c.k === 'u2'" #actions>
          <el-switch
            v-model="showU2PreviousYear"
            active-text="含上年对比"
            inactive-text="仅当年"
            size="small"
          />
        </template>
      </ChartTableCard>
      <div v-else-if="c.e" class="cgv2-cs-midstream__empty-cell"
        ><CountryEmptyState :variant="c.e.v" :meta="c.e.m"
      /></div>
    </template>
  </div>
  <ChainSection
    v-else
    chain="midstream"
    :title="chainTitle || fallbackChainTitle"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-midstream">
      <template v-for="c in allCards" :key="c.k">
        <ChartTableCard
          v-if="c.has"
          :title="c.t"
          :option="c.o.value"
          :meta="c.m"
          :badge="c.badge"
          :loading="loading"
          :height="c.h"
          class="cgv2-cs-midstream__card"
        >
          <template v-if="c.k === 'u2'" #actions>
            <el-switch
              v-model="showU2PreviousYear"
              active-text="含上年对比"
              inactive-text="仅当年"
              size="small"
            />
          </template>
        </ChartTableCard>
        <div v-else-if="c.e" class="cgv2-cs-midstream__empty-cell"
          ><CountryEmptyState :variant="c.e.v" :meta="c.e.m"
        /></div>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryMidstreamSection — 中游段（屠宰/产量/存栏）29 张（5+13+11）
   * 翻译字典 → @/utils/cattle-global/midstream-labels
   * cards 构建 → composables/use-midstream-cards
   */
  defineOptions({ name: 'CountryMidstreamSection' })
  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import type { MidstreamCard } from '../../composables/use-midstream-shared'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { useMidstreamCards } from '../../composables/use-midstream-cards'
  import {
    buildMultiLineChart,
    buildStackedBarChart,
    buildBarChart,
    buildAreaChart
  } from '@/utils/cattle-global/echarts-builder'
  import { MIDSTREAM_LABELS, EURO_STALE_NOTE } from '@/utils/cattle-global/midstream-labels'
  import type { EChartsCoreOption } from 'echarts/core'

  /** 翻译 helper —— 6 国品类分解等本地图表标签 */
  const t = (s: string): string => MIDSTREAM_LABELS[s] || s

  const props = defineProps<
    CountrySectionProps & { open: boolean; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const { cards, showU2PreviousYear } = useMidstreamCards(
    props.countryId,
    props.data,
    props.loading
  )

  // ── EU Tab 补全：USDA PSD 牛肉供需平衡表 ──
  const hasUsdaPsd = computed(() => !!props.data.extended?.usdaPsdBalanceSheet?.beef?.length)
  const usdaBeefOption = computed<EChartsCoreOption | null>(() => {
    const sheet = props.data.extended?.usdaPsdBalanceSheet
    if (!sheet?.beef?.length) return null
    return buildMultiLineChart(
      [
        {
          name: '产量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.beef.map((d: any) => ({ date: String(d.year), value: d.production })),
          unit: '千吨 CWE'
        },
        {
          name: '国内消费',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.beef.map((d: any) => ({
            date: String(d.year),
            value: d.domesticConsumption
          })),
          unit: '千吨 CWE'
        },
        {
          name: '出口',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.beef.map((d: any) => ({ date: String(d.year), value: d.exports })),
          unit: '千吨 CWE'
        },
        {
          name: '进口',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.beef.map((d: any) => ({ date: String(d.year), value: d.imports })),
          unit: '千吨 CWE'
        }
      ],
      'EU 牛肉供需平衡表'
    )
  })
  const usdaBeefCard = computed(() => ({
    k: 'eu_usda_beef',
    has: props.countryId === 'europe' && hasUsdaPsd.value,
    t: 'EU 牛肉供需平衡表',
    m: {
      frequency: '年度',
      source: 'USDA FAS PSD',
      unit: '千吨 CWE',
      updateFrequency: '每月12号左右（WASDE 发布）'
    },
    o: usdaBeefOption
  }))

  // ── EU Tab 补全：USDA PSD 活牛供需平衡表 ──
  const usdaCattleOption = computed<EChartsCoreOption | null>(() => {
    const sheet = props.data.extended?.usdaPsdBalanceSheet
    if (!sheet?.cattle?.length) return null
    return buildMultiLineChart(
      [
        {
          name: '期初库存',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.cattle.map((d: any) => ({ date: String(d.year), value: d.beginningStocks })),
          unit: '千头'
        },
        {
          name: '产量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.cattle.map((d: any) => ({ date: String(d.year), value: d.production })),
          unit: '千头'
        },
        {
          name: '进口',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.cattle.map((d: any) => ({ date: String(d.year), value: d.imports })),
          unit: '千头'
        },
        {
          name: '出口',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: sheet.cattle.map((d: any) => ({ date: String(d.year), value: d.exports })),
          unit: '千头'
        }
      ],
      'EU 活牛供需平衡表'
    )
  })
  const usdaCattleCard = computed(() => ({
    k: 'eu_usda_cattle',
    has: props.countryId === 'europe' && hasUsdaPsd.value,
    t: 'EU 活牛供需平衡表',
    m: {
      frequency: '年度',
      source: 'USDA FAS PSD',
      unit: '千头',
      updateFrequency: '每月12号左右（WASDE 发布）'
    },
    o: usdaCattleOption
  }))

  // ── EU Tab 补全：Eurostat 屠宰年龄/性别细分 ──
  const hasEuroSlaughterByAge = computed(
    () => (props.data.extended?.euroSlaughterByAge?.length ?? 0) > 0
  )
  const euroSlaughterByAgeOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.euroSlaughterByAge
    if (!items?.length) return null
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const years = [...new Set(items.map((d: any) => d.date))].sort()
    const data = years.map((y) => {
      const categories: Record<string, number> = {}
      items
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .filter((i: any) => i.date === y)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .forEach((i: any) => {
          categories[i.category] = (categories[i.category] || 0) + i.head / 1000
        })
      return { date: String(y), categories }
    })
    return buildStackedBarChart(data, {
      frequency: '年度',
      source: 'Eurostat apro_mt_lscatl',
      unit: '千头'
    } as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  })
  const euroSlaughterByAgeCard = computed(() => ({
    k: 'eu_slaughter_age',
    has: props.countryId === 'europe' && hasEuroSlaughterByAge.value,
    t: 'EU 屠宰结构（按年龄/性别）',
    m: {
      frequency: '年度',
      source: 'Eurostat apro_mt_lscatl',
      unit: '千头',
      updateFrequency: '每月15号左右'
    },
    o: euroSlaughterByAgeOption
  }))

  // ── EU Tab 补全：Eurostat 牛肉屠宰量（euro_meat_balance 孤儿表接入）──
  const hasEuroMeatBalance = computed(
    () => (props.data.extended?.euroMeatBalance?.has ?? false) && props.countryId === 'europe'
  )
  const euroMeatBalanceTrendOption = computed<EChartsCoreOption | null>(() => {
    const b = props.data.extended?.euroMeatBalance
    if (!b?.has) return null
    return buildAreaChart(b.eu27Trend, 'EU27 牛肉屠宰量趋势（千头）', undefined, {
      frequency: '年度',
      source: 'Eurostat apro_mt_pann',
      unit: '千头'
    } as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  })
  const euroMeatBalanceStatesOption = computed<EChartsCoreOption | null>(() => {
    const b = props.data.extended?.euroMeatBalance
    if (!b?.has) return null

    const cats = (b.topStates as any[]).map((s) => s.geo) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）

    const vals = (b.topStates as any[]).map((s) => s.value) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    return buildBarChart(cats, vals, '各成员国牛肉屠宰量（最新年 Top15，千头）', '千头', {
      frequency: '年度',
      source: 'Eurostat apro_mt_pann',
      unit: '千头'
    } as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  })
  const euroMeatBalanceTrendCard = computed(() => ({
    k: 'eu_meat_balance_trend',
    has: hasEuroMeatBalance.value,
    t: 'EU 牛肉屠宰量趋势（EU27，千头）',
    m: {
      frequency: '年度',
      source: 'Eurostat apro_mt_pann（肉类平衡表，实测仅含 SLAUGHT 屠宰分量）',
      unit: '千头'
    },
    o: euroMeatBalanceTrendOption
  }))
  const euroMeatBalanceStatesCard = computed(() => ({
    k: 'eu_meat_balance_states',
    has: hasEuroMeatBalance.value,
    t: 'EU 各成员国牛肉屠宰量（Top 15）',
    m: {
      frequency: '年度',
      source: 'Eurostat apro_mt_pann',
      unit: '千头'
    },
    o: euroMeatBalanceStatesOption
  }))

  /** EU Tab 补全：在 eu3 之后插入 USDA PSD 和 Eurostat 屠宰卡片 */
  const allCards = computed(() => {
    const base = cards.value
    const result = [...base]
    // EU Tab 补全：在 eu3 之后插入 USDA PSD 和 Eurostat 屠宰卡片
    const eu3Idx = result.findIndex((c) => c.k === 'eu3')
    if (eu3Idx !== -1 && props.countryId === 'europe') {
      result.splice(
        eu3Idx + 1,
        0,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        usdaBeefCard.value as any,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        usdaCattleCard.value as any,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        euroSlaughterByAgeCard.value as any,

        euroFatprotCard.value as any, // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）

        euroMeatBalanceTrendCard.value as any, // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）

        euroMeatBalanceStatesCard.value as any // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      )
    }
    // 6 国补全：品类分解卡片（MX/PY/IN/JP/KR/ZA）
    if (hasCategoryBreakdown.value) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      result.push(categoryBreakdownCard.value as any)
    }
    // ── 韩国 FAOSTAT 官方源待补（决策 C：接受空态，S2/S3/S4 指标待补—韩国官方源接入中）──
    // 韩国 CountryMetaSet 声明 slaughter/inventory/production=FAOSTAT，但 cattle_fao.db 无韩国产销/存栏平衡表（QCL/QI DROP），
    // 且 KREI 零网络调用、无开放 API（Cody 实测）。按决策 C 显式空态，不伪造数据（ADR-001 数据红线）。
    if (props.countryId === 'korea') {
      const krFaostatPending = [
        {
          k: 'kr_faostat_slaughter_pending',
          has: false,
          t: '韩国牛屠宰量趋势',
          m: {
            frequency: '年度',
            source: 'KREI / KOSIS（韩国官方源接入中）',
            unit: '头',
            updateFrequency: '待接入'
          },
          h: '360px',
          o: computed(() => null),
          e: {
            v: 'db-missing',
            m: {
              frequency: '年度',
              source: 'KREI / KOSIS（韩国官方源接入中）',
              unit: '头',
              updateFrequency: '待接入'
            }
          }
        },
        {
          k: 'kr_faostat_inventory_pending',
          has: false,
          t: '韩国活牛存栏趋势',
          m: {
            frequency: '年度',
            source: 'KREI / KOSIS（韩国官方源接入中）',
            unit: '头',
            updateFrequency: '待接入'
          },
          h: '360px',
          o: computed(() => null),
          e: {
            v: 'db-missing',
            m: {
              frequency: '年度',
              source: 'KREI / KOSIS（韩国官方源接入中）',
              unit: '头',
              updateFrequency: '待接入'
            }
          }
        },
        {
          k: 'kr_faostat_production_pending',
          has: false,
          t: '韩国牛肉产量趋势',
          m: {
            frequency: '年度',
            source: 'KREI / KOSIS（韩国官方源接入中）',
            unit: '吨',
            updateFrequency: '待接入'
          },
          h: '360px',
          o: computed(() => null),
          e: {
            v: 'db-missing',
            m: {
              frequency: '年度',
              source: 'KREI / KOSIS（韩国官方源接入中）',
              unit: '吨',
              updateFrequency: '待接入'
            }
          }
        }
      ]
      result.push(...(krFaostatPending as MidstreamCard[]))
    }
    // GAP2：日本产量趋势卡片
    if (hasJapanProduction.value) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      result.push(japanProductionCard.value as any)
    }
    // 日本 e-Stat 屠宰量 + 存栏量
    if (hasJapanSlaughter.value) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      result.push(japanSlaughterCard.value as any)
    }
    if (hasJapanInventory.value) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      result.push(japanInventoryCard.value as any)
    }
    return result
  })

  // ── 6 国补全：品类分解 ──
  const hasCategoryBreakdown = computed(
    () => (props.data.extended?.categoryBreakdown?.length ?? 0) > 0
  )
  const categoryBreakdownTitle = computed(() => {
    if (props.countryId === 'mexico') return '墨西哥屠宰量（汇总）'
    if (props.countryId === 'paraguay') return '巴拉圭屠宰品类分布'
    if (props.countryId === 'japan') return '日本和牛品类分布'
    if (props.countryId === 'korea') return '韩国韩牛品类分布'
    return '屠宰品类分布'
  })
  const categoryBreakdownOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.categoryBreakdown ?? []
    if (!items.length) return null
    // 按 (date, category) 聚合
    const dateMap = new Map<string, Map<string, number>>()
    for (const item of items) {
      const d = item.date.substring(0, 7) // 按月聚合
      if (!dateMap.has(d)) dateMap.set(d, new Map())
      const catMap = dateMap.get(d)!
      catMap.set(item.category, (catMap.get(item.category) || 0) + item.head)
    }
    const dates = [...dateMap.keys()].sort()
    const allCategories = new Set<string>()
    for (const [, catMap] of dateMap) {
      for (const cat of catMap.keys()) allCategories.add(cat)
    }
    const data = dates.map((d) => {
      const catMap = dateMap.get(d)!
      const categories: Record<string, number> = {}
      for (const cat of allCategories) {
        categories[t(cat)] = Math.round((catMap.get(cat) || 0) / 1000)
      }
      return { date: d, categories }
    })
    return buildStackedBarChart(data, {
      frequency: '月度',
      source:
        props.countryId === 'mexico'
          ? '占位数据（无真实源）'
          : props.countryId === 'paraguay'
            ? 'SENACSA'
            : props.countryId === 'japan'
              ? 'MAFF'
              : props.countryId === 'korea'
                ? 'KREI'
                : '本国统计',
      unit: '千头'
    } as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  })
  const categoryBreakdownCard = computed(() => ({
    k: 'category_breakdown',
    has: hasCategoryBreakdown.value,
    t: categoryBreakdownTitle.value,
    m: { frequency: '月度', source: '本国统计', unit: '千头', updateFrequency: '每月15号左右' },
    o: categoryBreakdownOption
  }))

  // ── GAP2：日本牛肉产量趋势（japan_estat_production → japan_production 回退） ──
  const hasJapanProduction = computed(
    () =>
      props.countryId === 'japan' && (props.data.extended?.japanEstatProduction?.length ?? 0) > 0
  )
  const japanProductionOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.japanEstatProduction ?? []
    if (!items.length) return null
    return buildMultiLineChart(
      [
        {
          name: '产量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: items.map((d: any) => ({ date: d.date, value: d.production })),
          unit: '吨'
        },
        {
          name: '屠宰',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: items.map((d: any) => ({ date: d.date, value: d.slaughter })),
          unit: '头'
        }
      ],
      '日本牛肉产量与屠宰趋势'
    )
  })
  const japanProductionCard = computed(() => ({
    k: 'japan_production',
    has: hasJapanProduction.value,
    t: '日本牛肉产量与屠宰趋势',
    m: {
      frequency: '月度',
      source: 'MAFF e-Stat',
      unit: '吨 / 头',
      updateFrequency: '每月15号左右'
    },
    o: japanProductionOption,
    h: '360px'
  }))

  // ── 日本 e-Stat 屠宰量趋势（japan_estat_slaughter）──
  const hasJapanSlaughter = computed(
    () => props.countryId === 'japan' && (props.data.extended?.japanEstatSlaughter?.length ?? 0) > 0
  )
  const japanSlaughterOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.japanEstatSlaughter ?? []
    if (!items.length) return null
    return buildMultiLineChart(
      [
        {
          name: '屠宰量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: items.map((d: any) => ({ date: d.date, value: d.slaughter })),
          unit: '头'
        }
      ],
      '日本牛屠宰量趋势'
    )
  })
  const japanSlaughterCard = computed(() => ({
    k: 'japan_slaughter',
    has: hasJapanSlaughter.value,
    t: '日本牛屠宰量趋势',
    m: {
      frequency: '月度',
      source: 'e-Stat 畜産物流通調査',
      unit: '头',
      updateFrequency: '每月15号左右'
    },
    o: japanSlaughterOption,
    h: '360px'
  }))

  // ── 日本 e-Stat 存栏量趋势（japan_estat_inventory）──
  const hasJapanInventory = computed(
    () => props.countryId === 'japan' && (props.data.extended?.japanEstatInventory?.length ?? 0) > 0
  )
  const japanInventoryOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.japanEstatInventory ?? []
    if (!items.length) return null
    return buildMultiLineChart(
      [
        {
          name: '存栏量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: items.map((d: any) => ({ date: d.date, value: d.inventory })),
          unit: '头'
        }
      ],
      '日本牛存栏量趋势'
    )
  })
  const japanInventoryCard = computed(() => ({
    k: 'japan_inventory',
    has: hasJapanInventory.value,
    t: '日本牛存栏量趋势',
    m: { frequency: '年度', source: 'e-Stat 畜産統計', unit: '头', updateFrequency: '每年' },
    o: japanInventoryOption,
    h: '360px'
  }))

  // ── EU 乳脂肪/蛋白含量趋势（euro_fatprot）──
  const hasEuroFatprot = computed(
    () => props.countryId === 'europe' && (props.data.extended?.euroFatprot?.length ?? 0) > 0
  )
  const euroFatprotOption = computed<EChartsCoreOption | null>(() => {
    const items = props.data.extended?.euroFatprot ?? []
    if (!items.length) return null
    const byProduct = new Map<string, { date: string; value: number }[]>()
    for (const item of items) {
      if (!byProduct.has(item.product)) byProduct.set(item.product, [])
      byProduct.get(item.product)!.push({ date: item.date, value: item.value })
    }
    const series = [...byProduct.entries()].map(([name, data]) => ({
      name,
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: '%'
    }))
    return buildMultiLineChart(series, 'EU 乳脂肪/蛋白含量趋势')
  })
  const euroFatprotCard = computed(() => ({
    k: 'euro_fatprot',
    has: hasEuroFatprot.value,
    badge: '源停更',
    t: 'EU 乳脂肪/蛋白含量趋势',
    m: {
      frequency: '年度',
      source: 'Eurostat apro_mk_fatprot',
      unit: '%',
      updateFrequency: '每月15号左右',
      note: EURO_STALE_NOTE
    },
    o: euroFatprotOption,
    h: '360px'
  }))

  // 默认链标题（仅当父组件未传 chainTitle 时生效）。乌拉圭无存栏数据，去掉"存栏"。
  const fallbackChainTitle = computed(() =>
    props.countryId === 'uruguay' ? '中游 · 屠宰 / 产量' : '中游 · 屠宰 / 产量 / 存栏'
  )

  const chartCount = computed(() => allCards.value.filter((c) => c.has).length)

  // 供欧盟 Tab 合并 composite 通过 ref 读取图表数量
  defineExpose({ chartCount })
</script>

<style scoped lang="scss">
  // CRITICAL: 子卡片不能继承父 flex-direction:column（否则破坏 ChainSection 2 列 grid）
  .cgv2-cs-midstream {
    display: contents;
  }

  .cgv2-cs-midstream__card {
    width: 100%;
  }

  .cgv2-cs-midstream__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
