<!--
  EuropeLiveCattleComposite — S2 养殖（欧盟 + 英国合并）

  合并：CountryUpstreamSection 中欧盟可见的图表（Agridata 活牛价格 / Eurostat 价格指数 /
  原料奶 / 乳制品 / 牛肉产量）+ UKLiveCattleSection 的 AHDB 胴体价格图表。
  在一个 ChainSection 下按顺序放置。EU 与 UK 数据分别来自顶层 data 与 data.ukData。

  注：欧盟上游 EU 专属图表逻辑直接复用 CountryUpstreamSection 的 EU 分支
  （与 AustraliaLiveCattleComposite 复用 EU 上游图表思路一致），避免改动通用段组件。
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- EU：Agridata 活牛价格（周度） -->
      <ChartTableCard
        v-if="hasAgridataLivePrices"
        title="EU 活牛价格（周度）"
        :option="agridataLivePricesOption"
        :meta="agridataLivePricesMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU：Eurostat 农产品产出价格指数 -->
      <ChartTableCard
        v-if="hasEuroPriceIndex"
        title="EU 农产品价格指数"
        :option="euroPriceIndexOption ?? {}"
        :meta="euroPriceIndexMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU：原料奶收购价格（按成员国多线） -->
      <ChartTableCard
        v-if="hasEuroMilkPrice"
        title="EU 原料奶收购价格（按成员国）"
        badge="源停更"
        :option="euroMilkPriceOption"
        :meta="euroMilkPriceMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU：农作物价格指数（按成员国多线） -->
      <ChartTableCard
        v-if="hasEuroCropPrice"
        title="EU 农作物价格指数（按成员国）"
        :option="euroCropPriceOption"
        :meta="euroCropPriceMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU：Agridata 乳制品价格（产品选择器 + 各成员国多线） -->
      <ChartTableCard
        v-if="hasAgridataDairy"
        :title="`EU 乳制品价格 — ${currentDairyGroup?.productLabel ?? ''}`"
        :option="dairyPriceOption ?? {}"
        :meta="dairyPriceMeta"
        :loading="loading"
        height="400px"
      >
        <template #title-extra>
          <el-select
            v-model="currentDairyProduct"
            size="small"
            style="width: 160px"
            placeholder="选择乳制品"
          >
            <el-option
              v-for="opt in dairySelectOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </template>
      </ChartTableCard>
      <!-- EU：Agridata 原料奶价格（产品选择器 + 各成员国多线） -->
      <ChartTableCard
        v-if="hasAgridataRawMilk"
        :title="`EU 原料奶价格 — ${currentRawMilkGroup?.productLabel ?? ''}`"
        :option="rawMilkPriceOption ?? {}"
        :meta="rawMilkPriceMeta"
        :loading="loading"
        height="400px"
      >
        <template #title-extra>
          <el-select
            v-model="currentRawMilkProduct"
            size="small"
            style="width: 160px"
            placeholder="选择原料奶类型"
          >
            <el-option
              v-for="opt in rawMilkSelectOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </template>
      </ChartTableCard>
      <!-- EU：牛肉产量 -->
      <ChartTableCard
        v-if="hasProductionArea"
        :title="productionAreaTitle"
        :option="productionAreaOption"
        :meta="productionAreaMeta"
        :loading="loading"
        height="360px"
      />

      <!-- UK：AHDB 胴体价格（加权均价 / 维度对比 / 品种） -->
      <UKLiveCattleSection
        ref="ukRef"
        :data="ukData"
        country-id="uk"
        :embedded="true"
        :loading="loading"
        :open="open"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'EuropeLiveCattleComposite' })

  import { computed, ref, watch } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import UKLiveCattleSection from '../uk/UKLiveCattleSection.vue'
  import { buildMultiLineChart, buildAreaChart } from '@/utils/cattle-global/echarts-builder'
  import { EURO_STALE_NOTE } from '@/utils/cattle-global/midstream-labels'

  const props = defineProps<{
    data?: any // eslint-disable-line @typescript-eslint/no-explicit-any
    countryId?: string
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const ukData = computed(() => props.data?.ukData ?? null)

  const ukRef = ref<any>(null) // eslint-disable-line @typescript-eslint/no-explicit-any

  // ── EU 专属：Agridata 活牛价格堆积图 ──
  const hasAgridataLivePrices = computed(
    () => (props.data?.extended?.agridataLivePrices?.length ?? 0) > 0
  )
  const agridataLivePricesOption = computed(() =>
    buildMultiLineChart(props.data?.extended?.agridataLivePrices ?? [], 'EU 活牛价格（周度）')
  )
  const agridataLivePricesMeta = {
    frequency: '周度',
    source: 'Agridata EU',
    unit: '€/100Kg',
    updateFrequency: '每周'
  }

  // ── EU 专属：Eurostat 农产品产出价格指数 ──
  const EURO_PRICE_ITEM_ZH: Record<string, string> = {
    AM010000: '农作物产品（总计）',
    AM011000: '谷物（总计）',
    AM011100: '普通小麦（软粒）',
    AM011200: '硬粒小麦',
    AM012000: '大麦',
    AM013000: '玉米',
    AM013100: '谷粒玉米',
    AM013200: '黑麦',
    AM014000: '燕麦',
    AM015000: '稻谷',
    AM016000: '其他谷物',
    AM040000: '畜产品（总计）',
    AM041000: '牛奶及乳制品（总计）',
    AM041100: '生牛乳',
    AM041200: '全脂鲜奶',
    AM041900: '乳制品（其他）',
    AM041910: '黄油',
    AM041920: '奶酪',
    AM041930: '脱脂奶粉',
    AM041940: '全脂奶粉',
    AM041950: '炼乳',
    AM041960: '酸奶',
    AM041970: '酪乳',
    AM041980: '乳清',
    AM050000: '肉类（总计）',
    AM051000: '牛肉（总计）',
    AM051100: '犊牛肉',
    AM051200: '其他牛肉',
    AM060000: '活畜（总计）',
    AM061000: '牛（总计）',
    AM061100: '犊牛',
    AM061200: '肉牛',
    AM061300: '奶牛',
    AM140000: '农业产出价格指数（总计）',
    AM141000: '农业总产出（基准）'
  }
  const hasEuroPriceIndex = computed(() => (props.data?.extended?.euroPriceIndex?.length ?? 0) > 0)

  const euroPriceIndexOption = computed(() => {
    const items: any[] = props.data?.extended?.euroPriceIndex ?? [] // eslint-disable-line @typescript-eslint/no-explicit-any
    if (!items.length) return null

    const periods: any[] = [...new Set(items.map((d) => d.period))].sort() // eslint-disable-line @typescript-eslint/no-explicit-any

    const categories: any[] = [...new Set(items.map((d) => d.item))] // eslint-disable-line @typescript-eslint/no-explicit-any

    const series = categories.map((cat) => ({
      name: EURO_PRICE_ITEM_ZH[cat] || cat,
      data: periods

        .map((p) => {
          const item = items.find((i) => i.period === p && i.item === cat)
          return item ? { date: p, value: item.value } : { date: p, value: 0 }
        })
        .filter(
          (
            d: { date: any; value: number } // eslint-disable-line @typescript-eslint/no-explicit-any
          ) => d.value !== 0 || periods.indexOf(d.date) === periods.length - 1
        ),
      unit: '指数'
    }))
    return buildMultiLineChart(series, 'EU 农产品价格指数')
  })
  const euroPriceIndexMeta = {
    frequency: '月度',
    source: 'Eurostat apri_pi20_outa',
    unit: '指数 (2015=100)',
    updateFrequency: '每月15号左右'
  }

  // ── EU 专属：原料奶收购价格（按成员国多线）──
  const hasEuroMilkPrice = computed(() => (props.data?.extended?.euroMilkPrice?.length ?? 0) > 0)
  const euroMilkPriceOption = computed(() =>
    buildMultiLineChart(props.data?.extended?.euroMilkPrice ?? [], 'EU 原料奶收购价格（按成员国）')
  )
  const euroMilkPriceMeta = {
    badge: '源停更',
    frequency: '年度',
    source: 'Eurostat agr_r_milkpr',
    unit: 'EUR/吨',
    updateFrequency: '每月15号左右',
    note: EURO_STALE_NOTE
  }

  // ── EU 专属：农作物价格指数（按成员国多线）──
  const hasEuroCropPrice = computed(() => (props.data?.extended?.euroCropPrice?.length ?? 0) > 0)
  const euroCropPriceOption = computed(() =>
    buildMultiLineChart(props.data?.extended?.euroCropPrice ?? [], 'EU 农作物价格指数（按成员国）')
  )
  const euroCropPriceMeta = {
    frequency: '年度',
    source: 'Eurostat apri_ap_crpouta',
    unit: '指数 (2015=100)',
    updateFrequency: '每月15号左右'
  }

  // ── EU 专属：Agridata 乳制品价格（产品选择器 + 各成员国多线）──
  const agridataDairyGroups = computed(() => props.data?.extended?.agridataDairyPrices ?? [])
  const hasAgridataDairy = computed(() => agridataDairyGroups.value.length > 0)
  const currentDairyProduct = ref('')
  const dairySelectOptions = computed(() =>
    agridataDairyGroups.value.map((g: { productName: string; productLabel: string }) => ({
      value: g.productName,
      label: g.productLabel
    }))
  )
  watch(
    dairySelectOptions,
    (opts) => {
      if (
        opts.length > 0 &&
        !opts.find((o: { value: string }) => o.value === currentDairyProduct.value)
      ) {
        currentDairyProduct.value = opts[0].value
      }
    },
    { immediate: true }
  )
  const currentDairyGroup = computed(
    () =>
      agridataDairyGroups.value.find(
        (g: { productName: string }) => g.productName === currentDairyProduct.value
      ) ?? null
  )
  const dairyPriceOption = computed(() => {
    const group = currentDairyGroup.value
    if (!group || !group.series.length) return null
    return buildMultiLineChart(group.series, `EU 乳制品价格 — ${group.productLabel}`)
  })
  const dairyPriceMeta = computed(() => ({
    frequency: '周度',
    source: 'Agridata EU',
    unit: '€/100Kg',
    updateFrequency: '每周'
  }))

  // ── EU 专属：Agridata 原料奶价格（产品选择器 + 各成员国多线）──
  const agridataRawMilkGroups = computed(() => props.data?.extended?.agridataRawMilkPrices ?? [])
  const hasAgridataRawMilk = computed(() => agridataRawMilkGroups.value.length > 0)
  const currentRawMilkProduct = ref('')
  const rawMilkSelectOptions = computed(() =>
    agridataRawMilkGroups.value.map((g: { productName: string; productLabel: string }) => ({
      value: g.productName,
      label: g.productLabel
    }))
  )
  watch(
    rawMilkSelectOptions,
    (opts) => {
      if (
        opts.length > 0 &&
        !opts.find((o: { value: string }) => o.value === currentRawMilkProduct.value)
      ) {
        currentRawMilkProduct.value = opts[0].value
      }
    },
    { immediate: true }
  )
  const currentRawMilkGroup = computed(
    () =>
      agridataRawMilkGroups.value.find(
        (g: { productName: string }) => g.productName === currentRawMilkProduct.value
      ) ?? null
  )
  const rawMilkPriceOption = computed(() => {
    const group = currentRawMilkGroup.value
    if (!group || !group.series.length) return null
    return buildMultiLineChart(group.series, `EU 原料奶价格 — ${group.productLabel}`)
  })
  const rawMilkPriceMeta = computed(() => ({
    frequency: '月度',
    source: 'Agridata EU',
    unit: '€/100Kg',
    updateFrequency: '每月15号左右'
  }))

  // ── EU 牛肉产量（production.area，标题已国别化）──
  const hasProductionArea = computed(() =>
    (props.data?.production?.area ?? []).some((r: { value?: number }) => (r.value ?? 0) > 0)
  )
  const productionAreaTitle = computed(() => '欧洲牛肉产量')
  const productionAreaOption = computed<ReturnType<typeof buildAreaChart>>(() => {
    const area = props.data?.production?.area ?? []
    return buildAreaChart(area, productionAreaTitle.value)
  })
  const productionAreaMeta = computed(() => ({
    frequency: '年度',
    source: '本国统计',
    unit: '千吨 CWE',
    updateFrequency: '每月15号左右'
  }))

  // ── 图表计数（EU 专属图 + UK 段图）──
  const chartCount = computed(() => {
    let n = 0
    if (hasAgridataLivePrices.value) n++
    if (hasEuroPriceIndex.value) n++
    if (hasEuroMilkPrice.value) n++
    if (hasEuroCropPrice.value) n++
    if (hasAgridataDairy.value) n++
    if (hasAgridataRawMilk.value) n++
    if (hasProductionArea.value) n++
    n += ukRef.value?.chartCount ?? 0
    return n
  })
</script>
