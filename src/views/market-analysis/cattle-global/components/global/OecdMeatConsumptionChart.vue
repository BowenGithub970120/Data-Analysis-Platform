<script setup lang="ts">
  /**
   * OecdMeatConsumptionChart — OECD-FAO 牛肉人均消费量折线图
   *
   * 展示 10 个主要国家的人均牛肉消费量（含历史+预测数据）。
   * 历史年份为实线，预测年份为虚线。
   * 自带数据获取逻辑（调用 getOecdMeatConsumption API）。
   */
  import { ref, computed, onMounted } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { OecdMeatConsumptionRecord } from '@/types/cattle-global'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { getOecdMeatConsumption } from '@/api/market/cattle-global'

  defineOptions({ name: 'OecdMeatConsumptionChart' })

  // ── 国家配色 + 中文名 ──
  const COUNTRY_META: Record<string, { color: string; name: string }> = {
    USA: { color: '#5470c6', name: '美国' },
    BRA: { color: '#91cc75', name: '巴西' },
    ARG: { color: '#fac858', name: '阿根廷' },
    URY: { color: '#ee6666', name: '乌拉圭' },
    AUS: { color: '#73c0de', name: '澳大利亚' },
    CAN: { color: '#3ba272', name: '加拿大' },
    EU: { color: '#fc8452', name: '欧盟' },
    GBR: { color: '#9a60b4', name: '英国' },
    NZL: { color: '#ea7ccc', name: '新西兰' },
    CHN: { color: '#c1232b', name: '中国' }
  }

  // ── 数据加载 ──
  const rawData = ref<OecdMeatConsumptionRecord[] | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function loadData() {
    loading.value = true
    error.value = null
    try {
      const res: any = await getOecdMeatConsumption()
      // 后端返回 {success, data: {records, countries, years, total}}
      // createRawApi 的 parseRawResponse 直接返回 res.json()
      const records = Array.isArray(res?.data?.records) ? res.data.records : (Array.isArray(res?.data) ? res.data : null)
      if (Array.isArray(records) && records.length > 0) {
        rawData.value = records
      } else {
        error.value = '暂无 OECD 牛肉人均消费量数据'
      }
    } catch (err: any) {
      error.value = `OECD 数据加载失败: ${err?.message ?? String(err)}`
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })

  // ── 构建 ECharts 配置 ──
  const chartOption = computed<EChartsCoreOption>(() => {
    if (!rawData.value || rawData.value.length === 0) {
      return {} as EChartsCoreOption
    }

    const records = rawData.value

    // 按国家分组
    const countryMap = new Map<string, OecdMeatConsumptionRecord[]>()
    for (const rec of records) {
      if (!countryMap.has(rec.country_code)) countryMap.set(rec.country_code, [])
      countryMap.get(rec.country_code)!.push(rec)
    }

    // 收集所有年份
    const allYears = [...new Set(records.map((r) => r.year))].sort((a, b) => a - b)

    // 预测起始年份
    const forecastStartYear =
      records
        .filter((r) => r.is_forecast)
        .map((r) => r.year)
        .sort((a, b) => a - b)[0] ?? Infinity

    // 构建 series
    const series: any[] = []
    for (const [code, countryRecords] of countryMap) {
      countryRecords.sort((a, b) => a.year - b.year)

      const historical = countryRecords.filter((r) => !r.is_forecast)
      const forecast = countryRecords.filter((r) => r.is_forecast)

      const meta = COUNTRY_META[code]
      const color = meta?.color ?? '#999'
      const displayName = meta?.name ?? code

      // 历史数据（实线）
      // 注意：xAxis 是 category 类型，data 元素是字符串年份。
      // series data 使用 [xValue, yValue] 格式时，xValue 必须与 xAxis.data 中的类别名精确匹配。
      // r.year 是 number，需转为 String 以匹配 allYears.map(String) 的类别名。
      if (historical.length > 0) {
        series.push({
          name: displayName,
          type: 'line',
          data: historical.map((r) => [String(r.year), r.value]),
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          lineStyle: { color, width: 2, type: 'solid' as const },
          itemStyle: { color }
        })
      }

      // 预测数据（虚线），从最后一个历史点连接
      if (forecast.length > 0) {
        const lastHist = historical.length > 0 ? historical[historical.length - 1] : null
        const forecastData: [string, number][] = []
        if (lastHist) forecastData.push([String(lastHist.year), lastHist.value])
        forecastData.push(...forecast.map((r) => [String(r.year), r.value] as [string, number]))

        series.push({
          name: displayName,
          type: 'line',
          data: forecastData,
          smooth: true,
          symbol: 'diamond',
          symbolSize: 4,
          lineStyle: { color, width: 2, type: 'dashed' as const },
          itemStyle: { color },
          connectNulls: true
        })
      }
    }

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const year = params[0]?.axisValue ?? ''
          const isFc = forecastStartYear && parseInt(year) >= forecastStartYear
          let html = `<div style="font-weight:600;margin-bottom:4px;color:var(--text-primary, #323251)">${year} 年${isFc ? ' (预测)' : ''}</div>`
          for (const p of params) {
            const val = Array.isArray(p.value) ? p.value[1] : p.value
            html += `<div style="display:flex;align-items:center;gap:6px;color:var(--text-primary, #323251)">
            <span style="width:10px;height:10px;border-radius:50%;background:${p.color};display:inline-block"></span>
            <span>${p.seriesName}: <b>${typeof val === 'number' ? val.toFixed(2) : val} kg/人</b></span>
          </div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allYears.map(String),
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allYears.length > 25 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'kg/人',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    }
  })
</script>

<template>
  <div class="oecd-meat-chart">
    <ChartTableCard
      title="OECD-FAO 牛肉人均消费量"
      :option="chartOption"
      :loading="loading"
      :error="error"
      height="420px"
      :meta="{ frequency: '年度', source: 'OECD-FAO', unit: 'kg/人' }"
      @retry="loadData"
    />
  </div>
</template>

<style scoped lang="scss">
  .oecd-meat-chart {
    position: relative;
    width: 100%;
  }
</style>
