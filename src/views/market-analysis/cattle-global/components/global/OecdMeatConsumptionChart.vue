<script setup lang="ts">
  /**
   * OecdMeatConsumptionChart — OECD-FAO 牛肉人均消费量折线图
   *
   * 展示 10 个主要国家的人均牛肉消费量（含历史+预测数据）。
   * 历史年份为实线，预测年份为虚线。
   * 自带数据获取逻辑（调用 getOecdMeatConsumption API）。
   *
   * 2026-07 加固：
   *   - records 空数组不再视为错误，显示空态提示 + 数据采集按钮
   *   - chartOption 空数据时返回 null（而非 {}），避免 ECharts "Can't get DOM width or height"
   *   - 添加手动触发数据采集功能
   */
  import { ref, computed, onMounted } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { OecdMeatConsumptionRecord } from '@/types/cattle-global'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { getOecdMeatConsumption, fetchOecdData } from '@/api/market/cattle-global'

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
  const isEmpty = ref(false)
  const fetchingOecd = ref(false)
  const fetchMessage = ref<string | null>(null)

  async function loadData() {
    loading.value = true
    error.value = null
    isEmpty.value = false
    fetchMessage.value = null
    try {
      const res = await getOecdMeatConsumption()
      // 后端返回 {success, data: {records, countries, years, total}}
      // createRawApi 的 parseRawResponse 直接返回 res.json()
      const records = Array.isArray(res?.data?.records)
        ? res.data.records
        : Array.isArray(res?.data)
          ? res.data
          : null

      if (records === null) {
        // API 返回格式异常（既没有 data.records 也没有 data 数组）
        error.value = '数据格式异常，请稍后重试'
        return
      }

      if (records.length === 0) {
        // records 为空数组 → 数据尚未采集，显示空态而非错误
        isEmpty.value = true
        rawData.value = null
        return
      }

      rawData.value = records
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (err: any) {
      error.value = `OECD 数据加载失败: ${err?.message ?? String(err)}`
    } finally {
      loading.value = false
    }
  }

  /** 手动触发 OECD 数据采集 */
  async function triggerFetchOecdData() {
    fetchingOecd.value = true
    fetchMessage.value = null
    error.value = null
    try {
      const result = await fetchOecdData()
      if (result.success) {
        fetchMessage.value = `数据采集成功，已插入 ${result.rows_inserted} 条记录`
        // 采集成功后自动重新加载数据
        await loadData()
      } else {
        fetchMessage.value = `数据采集失败: ${result.error ?? '未知错误'}`
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (err: any) {
      fetchMessage.value = `数据采集请求失败: ${err?.message ?? String(err)}`
    } finally {
      fetchingOecd.value = false
    }
  }

  onMounted(() => {
    loadData()
  })

  // ── 构建 ECharts 配置 ──
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!rawData.value || rawData.value.length === 0) {
      return null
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
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const series: any[] = []
    for (const [code, countryRecords] of countryMap) {
      countryRecords.sort((a, b) => a.year - b.year)

      const historical = countryRecords.filter((r) => !r.is_forecast)
      const forecast = countryRecords.filter((r) => r.is_forecast)

      const meta = COUNTRY_META[code]
      const color = meta?.color ?? '#999'
      const displayName = meta?.name ?? code

      // 历史数据（实线）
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const year = params[0]?.axisValue ?? ''
          const isFc = forecastStartYear && parseInt(year) >= forecastStartYear
          let html = `<div style="font-weight:600;margin-bottom:4px;color:var(--text-primary, #323251)">${year} 年${isFc ? ' (预测)' : ''}</div>`
          for (const p of params) {
            const val = Array.isArray(p.value) ? p.value[1] : p.value
            html += `<div style="display:flex;align-items:center;gap:6px;color:var(--text-primary, #323251)">
            <span style="width:10px;height:10px;border-radius:50%;background:${p.color};display:inline-block"></span>
            <span>${p.seriesName}: <b>${typeof val === 'number' ? val.toFixed(2) : val} 千克/人</b></span>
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
        name: '千克/人',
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

  // ── 传给 ChartTableCard 的 error / option ──
  // 空数据时用 error 属性展示空态（而非返回空 {} 导致 ECharts 报错）
  const displayError = computed<string | null>(() => {
    if (error.value) return error.value
    if (isEmpty.value) return 'OECD-FAO 数据尚未采集，请先触发数据采集'
    if (fetchMessage.value) return fetchMessage.value
    return null
  })

  const displayOption = computed<EChartsCoreOption>(() => {
    return chartOption.value ?? ({} as EChartsCoreOption)
  })
</script>

<template>
  <div class="oecd-meat-chart">
    <ChartTableCard
      title="牛肉人均消费量"
      :option="displayOption"
      :loading="loading || fetchingOecd"
      :error="displayError"
      height="420px"
      :meta="{
        frequency: '年度',
        source: 'OECD-FAO',
        unit: 'kg/人',
        updateFrequency: '每年3月（OECD 农业统计）'
      }"
      @retry="loadData"
    >
      <!-- 空态时显示数据采集按钮 -->
      <template v-if="isEmpty" #title-extra>
        <button class="oecd-fetch-btn" :disabled="fetchingOecd" @click.stop="triggerFetchOecdData">
          {{ fetchingOecd ? '采集中...' : '触发数据采集' }}
        </button>
      </template>
    </ChartTableCard>
  </div>
</template>

<style scoped lang="scss">
  .oecd-meat-chart {
    position: relative;
    width: 100%;
  }

  .oecd-fetch-btn {
    display: inline-flex;
    align-items: center;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 500;
    color: #fff;
    cursor: pointer;
    background: var(--art-primary, #5b8def);
    border: none;
    border-radius: 4px;
    transition: opacity 0.2s;

    &:hover:not(:disabled) {
      opacity: 0.85;
    }

    &:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }
  }
</style>
