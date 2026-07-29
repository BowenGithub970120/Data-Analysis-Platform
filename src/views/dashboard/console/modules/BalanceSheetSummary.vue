<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'
    const gridColor = isDark ? '#3a3a3c' : '#e4e7ed'

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#3C2ECA' },
      { key: 'consumption', label: '消费', color: '#A9AEFF' },
      { key: 'exports', label: '出口', color: '#6F6FFF' },
      { key: 'imports', label: '进口', color: '#22A5F7' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: { color: m.color, borderRadius: [2, 2, 0, 0] },
      barMaxWidth: 16,
    }))

    chart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        bottom: 0,
        textStyle: { color: textColor, fontSize: 11 },
        itemWidth: 12,
        itemHeight: 8,
      },
      grid: { left: 40, right: 16, top: 16, bottom: 36 },
      xAxis: {
        type: 'category',
        data: categories,
        axisLine: { lineStyle: { color: gridColor } },
        axisLabel: { color: textColor, fontSize: 11, rotate: 15 },
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
        axisLabel: { color: textColor, fontSize: 11 },
      },
      series,
    })
  }

  function goToGlobal() {
    router.push({ path: '/market-analysis/cattle-global', query: { tab: 'global' } })
  }

  function handleResize() {
    chart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chart?.dispose()
    chart = null
  })
</script>

<style lang="scss" scoped>
  .balance-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      min-height: 180px;
      width: 100%;
    }
  }
</style>
<template>
  <div
    class="<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, on<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) =><template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r]<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e)<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5,<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data:<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText =<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color:<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data:<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: m.color },
            { offset: 1,<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: m.color },
            { offset: 1, color: hexToRgba(m.color, 0.35) },
          ],
        },
        borderRadius: [6, 6, 0<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: m.color },
            { offset: 1, color: hexToRgba(m.color, 0.35) },
          ],
        },
        borderRadius: [6, 6, 0, 0],
      },
      barMaxWidth: 16,
    }))

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: '<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: m.color },
            { offset: 1, color: hexToRgba(m.color, 0.35) },
          ],
        },
        borderRadius: [6, 6, 0, 0],
      },
      barMaxWidth: 16,
    }))

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: tooltipBg,
        borderColor: gridColor,
        textStyle: { color: tooltipText, fontSize: 12 },
<template>
  <div
    class="balance-card console-card console-card--clickable"
    @click="goToGlobal"
  >
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度',
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear = allData.length > 0 ? String(allData[0]['year' as keyof typeof allData[0]] || '') : ''

      const filtered = allData.filter(
        (r) => TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
        String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function hexToRgba(hex: string, alpha: number): string {
    const r = parseInt(hex.slice(1, 3), 16)
    const g = parseInt(hex.slice(3, 5), 16)
    const b = parseInt(hex.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${alpha})`
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const categories = data.map((r) => COUNTRY_LABELS[String(r['country' as keyof typeof r])] || String(r['country' as keyof typeof r]))
    const metrics = [
      { key: 'production', label: '产量', color: '#378add' },
      { key: 'consumption', label: '消费', color: '#06b6d4' },
      { key: 'exports', label: '出口', color: '#10b981' },
      { key: 'imports', label: '进口', color: '#f59e0b' },
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: m.color },
            { offset: 1, color: hexToRgba(m.color, 0.35) },
          ],
        },
        borderRadius: [6, 6, 0, 0],
      },
      barMaxWidth: 16,
    }))

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: tooltipBg,
        borderColor: gridColor,
        textStyle: { color: tooltipText, fontSize: 12 },
        formatter: (params: { name: string; marker: string; seriesName: string; value: number }[]) => {
          let result =