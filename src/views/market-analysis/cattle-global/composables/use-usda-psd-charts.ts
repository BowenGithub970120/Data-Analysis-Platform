/**
 * use-usda-psd-charts.ts — USDA PSD EU-27 供需平衡表图表 composable
 *
 * 数据来源: /balance-sheet/EU API，经由 country-aggregator 聚合到
 * CountryAggregatedData.extended.usdaPsdBalanceSheet。
 *
 * 输出两个图表:
 *   1. EU 牛肉供需平衡 — 产量/国内消费/出口/进口 四线
 *   2. EU 活牛供需平衡 — 期初存栏/期末存栏/新生牛犊/屠宰合计 四线
 */

import { computed, type ComputedRef } from 'vue'
import type { CountryAggregatedData, PriceSeries } from '@/types/cattle-global'
import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
import type { EChartsCoreOption } from 'echarts/core'

// ── 图表 1: EU 牛肉供需平衡 ──

export function useUsdaBeefBalanceChart(
  data: ComputedRef<CountryAggregatedData | null>,
  loading: ComputedRef<boolean>
) {
  const chartOption = computed<EChartsCoreOption | null>(() => {
    const sheet = data.value?.extended?.usdaPsdBalanceSheet
    if (!sheet?.beef?.length) return null

    const series: PriceSeries[] = [
      {
        name: '产量',
        data: sheet.beef.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.production
        })),
        unit: '千吨 CWE',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      },
      {
        name: '国内消费',
        data: sheet.beef.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.domesticConsumption
        })),
        unit: '千吨 CWE',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      },
      {
        name: '出口',
        data: sheet.beef.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.exports
        })),
        unit: '千吨 CWE',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      },
      {
        name: '进口',
        data: sheet.beef.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.imports
        })),
        unit: '千吨 CWE',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      }
    ]

    return buildMultiLineChart(series, undefined, {
      frequency: '年度',
      source: 'USDA FAS PS&D',
      unit: '千吨 CWE'
    })
  })

  return {
    chartOption,
    has: computed(() => !!data.value?.extended?.usdaPsdBalanceSheet?.beef?.length),
    loading,
    meta: computed(() => ({
      frequency: '年度',
      source: 'USDA FAS PS&D',
      unit: '千吨 CWE',
      updateFrequency: '每月12号左右（WASDE 发布）'
    }))
  }
}

// ── 图表 2: EU 活牛供需平衡 ──

export function useUsdaCattleBalanceChart(
  data: ComputedRef<CountryAggregatedData | null>,
  loading: ComputedRef<boolean>
) {
  const chartOption = computed<EChartsCoreOption | null>(() => {
    const sheet = data.value?.extended?.usdaPsdBalanceSheet
    if (!sheet?.cattle?.length) return null

    const series: PriceSeries[] = [
      {
        name: '期初存栏',
        data: sheet.cattle.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.beginningStocks
        })),
        unit: '千头',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      },
      {
        name: '期末存栏',
        data: sheet.cattle.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.endingStocks
        })),
        unit: '千头',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      },
      {
        name: '新生牛犊',
        data: sheet.cattle.map((d) => ({
          date: `${d.year}${d.is_forecast ? 'E' : ''}`,
          value: d.production
        })),
        unit: '千头',
        frequency: '年度',
        source: 'USDA FAS PS&D'
      }
      // TODO: slaughter_total 字段待后端补充，暂时移除屠宰合计序列
      // {
      //   name: '屠宰合计',
      //   data: sheet.cattle.map((d) => ({ date: `${d.year}${d.is_forecast ? 'E' : ''}`, value: d.slaughter_total })),
      //   unit: '千头',
      //   frequency: '年度',
      //   source: 'USDA FAS PS&D',
      // },
    ]

    return buildMultiLineChart(series, undefined, {
      frequency: '年度',
      source: 'USDA FAS PS&D',
      unit: '千头'
    })
  })

  return {
    chartOption,
    has: computed(() => !!data.value?.extended?.usdaPsdBalanceSheet?.cattle?.length),
    loading,
    meta: computed(() => ({
      frequency: '年度',
      source: 'USDA FAS PS&D',
      unit: '千头',
      updateFrequency: '每月12号左右（WASDE 发布）'
    }))
  }
}
