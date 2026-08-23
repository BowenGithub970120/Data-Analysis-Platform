<template>
  <ChainSection
    chain="upstream"
    :title="chainTitle || '上游 · 国际基准与贸易'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-upstream">
      <ChartTableCard
        v-if="hasPriceTrend && countryId !== 'new_zealand'"
        :title="priceTrendTitle"
        :option="priceTrendOption"
        :meta="priceTrendMetaWithoutUnit"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：Agridata 活牛价格堆积图（27 成员国）替代国际价格趋势 -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasAgridataLivePrices"
        title="EU 活牛价格（周度）"
        :option="agridataLivePricesOption"
        :meta="agridataLivePricesMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：Eurostat 农产品价格指数 -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasEuroPriceIndex"
        title="EU 农产品价格指数"
        :option="euroPriceIndexOption"
        :meta="euroPriceIndexMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：原料奶收购价格（按成员国多线） -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasEuroMilkPrice"
        title="EU 原料奶收购价格（按成员国）"
        :option="euroMilkPriceOption"
        :meta="euroMilkPriceMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：农作物价格指数（按成员国多线） -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasEuroCropPrice"
        title="EU 农作物价格指数（按成员国）"
        :option="euroCropPriceOption"
        :meta="euroCropPriceMeta"
        :loading="loading"
        height="360px"
      />
      <!-- EU 专属：Agridata 乳制品价格（产品选择器 + 各成员国多线） -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasAgridataDairy"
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
      <!-- EU 专属：Agridata 原料奶价格（产品选择器 + 各成员国多线） -->
      <ChartTableCard
        v-if="countryId === 'europe' && hasAgridataRawMilk"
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
      <CountryEmptyState
        v-else-if="countryId === 'new_zealand'"
        :variant="priceTrendEmptyVariant"
      />
      <ChartTableCard
        v-if="
          hasTrade &&
          countryId !== 'uruguay' &&
          countryId !== 'usa' &&
          countryId !== 'canada' &&
          countryId !== 'australia' &&
          countryId !== 'new_zealand' &&
          countryId !== 'europe'
        "
        title="进出口贸易流"
        :option="tradeMixedOption"
        :meta="data.trade.mixedMeta"
        :loading="loading"
        height="360px"
      />
      <ChartTableCard
        v-if="
          hasNet &&
          countryId !== 'uruguay' &&
          countryId !== 'usa' &&
          countryId !== 'canada' &&
          countryId !== 'australia' &&
          countryId !== 'new_zealand' &&
          countryId !== 'europe'
        "
        title="净出口额"
        :option="netTradeOption"
        :meta="data.trade.netTradeMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 加拿大上游：饲料作物播种面积 + 种子压榨 -->
      <ChartTableCard
        v-if="hasCropAcreage"
        title="饲料作物播种面积"
        :option="cropAcreageOption"
        :meta="{
          frequency: '年度',
          source: 'StatCan',
          unit: '英亩',
          updateFrequency: '每月15号左右'
        }"
        :loading="loading"
        height="360px"
      />
      <ChartTableCard
        v-if="hasSeedCrush"
        title="油籽压榨量"
        :option="seedCrushOption"
        :meta="canadaUpstreamMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 各国牛肉产量（production.area，标题已国别化） -->
      <ChartTableCard
        v-if="hasProductionArea"
        :title="productionAreaTitle"
        :option="productionAreaOption"
        :meta="data.production.areaMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 地区分解屠宰/产量（MX/IN/ZA state/province） -->
      <ChartTableCard
        v-if="hasRegionalBreakdown"
        :title="regionalBreakdownTitle"
        :option="regionalBreakdownOption"
        :meta="regionalBreakdownMeta"
        :loading="loading"
        height="360px"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryUpstreamSection — 上游段（国际基准与贸易）
   * 3 张图：FAO 价格趋势 / 进出口贸易流 / 净出口额
   */
  defineOptions({ name: 'CountryUpstreamSection' })

  import { computed, ref, watch } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '@/views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
  import {
    buildAreaChart,
    buildDivergingBarChart,
    buildMultiLineChart,
    buildTreemapChart
  } from '@/utils/cattle-global/echarts-builder'
  import { MIDSTREAM_LABELS } from '@/utils/cattle-global/midstream-labels'

  /** 翻译 helper —— 6 国地区分解等本地图表标签 */
  const t = (s: string): string => MIDSTREAM_LABELS[s] || s

  /** countryId → 中文国名（上游段卡片标题国别化，避免误标为“欧盟”） */
  const COUNTRY_ZH: Record<string, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    usa: '美国',
    canada: '加拿大',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    europe: '欧洲',
    mexico: '墨西哥',
    paraguay: '巴拉圭',
    japan: '日本',
    korea: '韩国',
    south_africa: '南非',
    uk: '英国'
  }
  const countryZh = (id: string): string => COUNTRY_ZH[id] ?? id

  const props = defineProps<CountrySectionProps & { open: boolean; chainTitle?: string }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 上游价格系列名翻译映射（DB 原文 → 中文）— 已迁移至各专属 extractor
  // 保留 PRICE_LABEL_MAP 供 seed crush 等系列名翻译使用

  // 图1：FAO 价格趋势（面积折线）— EU/NZ 等无本地价格表的国家返回空数组
  const hasPriceTrend = computed(() => props.data.overview.priceTrend.length > 0)
  // 该卡实际展示的是当前 tab 国家的本国牛肉价格（如乌拉圭=INAC 肥牛价），标题须国别化
  const priceTrendTitle = computed(() => `${countryZh(props.countryId)}牛肉价格`)
  // EU/NZ 没有价格数据是设计上无独立采集计划（不是采集失败/未覆盖）
  // EU 现在通过 Agridata 提供活牛价格堆积图，不再显示空态
  const priceTrendEmptyVariant = computed(() =>
    props.countryId === 'new_zealand' ? 'no-plan' : 'db-missing'
  )
  // NZ 上游价格趋势不显示单位（设计决策：无独立价格数据源）
  const priceTrendMetaWithoutUnit = computed(() => {
    const meta = props.data.overview.priceTrendMeta
    if (props.countryId === 'new_zealand' && meta) {
      return { ...meta, unit: '', updateFrequency: meta.updateFrequency || '每月15号左右' }
    }
    return meta
  })
  const priceTrendOption = computed(() =>
    buildAreaChart(props.data.overview.priceTrend, priceTrendTitle.value)
  )

  // EU 专属：Agridata 活牛价格堆积图（S2 养殖段，27 成员国）
  const hasAgridataLivePrices = computed(
    () => (props.data.extended?.agridataLivePrices?.length ?? 0) > 0
  )
  const agridataLivePricesOption = computed(() =>
    buildMultiLineChart(props.data.extended?.agridataLivePrices ?? [], 'EU 活牛价格（周度）')
  )
  const agridataLivePricesMeta = {
    frequency: '周度',
    source: 'Agridata EU',
    unit: '€/100Kg',
    updateFrequency: '每周'
  }

  // ── EU Tab 补全：Eurostat 价格指数 ──
  // Eurostat 农产品产出价格指数（apri_pi20_outa）item 维度 a*M 码表 → 中文。
  // 参考 Eurostat APRI 农业产出价格指数分类（a*M 8 位码，章节 01–14）。
  // 章节 07–14 末级名称依 Eurostat 分类推断，建议后续对照官方 item 标签复核。
  const EURO_PRICE_ITEM_ZH: Record<string, string> = {
    // 01 农作物产品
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
    AM019000: '谷物（其他）',
    // 02 根茎与工业作物
    AM020000: '根茎与工业作物（总计）',
    AM021000: '马铃薯（总计）',
    AM021100: '食用马铃薯',
    AM021200: '加工用马铃薯',
    AM021300: '种用马铃薯',
    AM021900: '马铃薯（其他）',
    AM022000: '甜菜',
    AM023000: '饲料根茎作物',
    AM024000: '工业作物',
    AM029000: '根茎与工业作物（其他）',
    AM029100: '其他工业作物',
    AM029200: '其他根茎作物',
    AM029900: '根茎与工业作物（未分类）',
    // 03 园艺产品
    AM030000: '园艺产品（总计）',
    AM032000: '蔬菜（总计）',
    AM033000: '水果（总计）',
    AM039000: '其他园艺产品',
    AM039100: '蔬菜（其他）',
    AM039200: '水果（其他）',
    AM039300: '花卉与观赏植物',
    AM039900: '园艺产品（未分类）',
    // 04 牛奶及乳制品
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
    AM041990: '其他乳制品',
    AM041999: '乳制品（未分类）',
    AM042000: '乳制品（细分总计）',
    // 05 肉类
    AM050000: '肉类（总计）',
    AM051000: '牛肉（总计）',
    AM051100: '犊牛肉',
    AM051200: '其他牛肉',
    AM052000: '猪肉（总计）',
    AM059000: '其他肉类',
    // 06 活畜
    AM060000: '活畜（总计）',
    AM061000: '牛（总计）',
    AM061100: '犊牛',
    AM061200: '肉牛',
    AM061300: '奶牛',
    AM061900: '牛（其他）',
    AM061910: '牛（细分 A）',
    AM061920: '牛（细分 B）',
    AM061930: '牛（细分 C）',
    AM061940: '牛（细分 D）',
    AM061941: '牛（细分 E）',
    AM061942: '牛（细分 F）',
    AM061990: '牛（其他细分）',
    AM062000: '猪（总计）',
    AM062100: '仔猪',
    AM062200: '育肥猪',
    AM062300: '种猪',
    AM062900: '猪（其他）',
    AM063000: '绵羊与山羊（总计）',
    AM064000: '羔羊',
    AM064100: '成年绵羊',
    AM064900: '山羊（其他）',
    AM065000: '家禽（总计）',
    AM065100: '肉鸡',
    AM065900: '其他家禽',
    // 07 其他畜产品（蛋、蜜等）[末级为推断]
    AM070000: '其他畜产品（总计）',
    AM073000: '蛋类（总计）',
    AM073100: '食用蛋',
    AM073200: '种蛋',
    AM078000: '蜂蜜与蜂蜡',
    // 08 水产品 [末级为推断]
    AM080000: '水产品（总计）',
    // 09 林产品 [末级为推断]
    AM090000: '林产品（总计）',
    AM091000: '工业圆木',
    AM092000: '薪柴',
    AM099000: '其他林产品',
    // 10 农业服务 [末级为推断]
    AM100000: '农业服务（总计）',
    AM101000: '机械作业服务',
    // 11 食品加工品 [末级为推断]
    AM110000: '食品加工品（总计）',
    AM111000: '谷物磨制品（总计）',
    AM111100: '面粉',
    AM111200: '米制品',
    AM112000: '糖与糖果',
    AM113000: '植物油',
    AM114000: '乳制品加工',
    AM115000: '肉制品（总计）',
    AM115100: '牛肉制品',
    AM115900: '其他肉制品',
    AM119000: '其他食品加工品',
    // 12 饮料与烟草 [末级为推断]
    AM120000: '饮料与烟草（总计）',
    AM121000: '酒精饮料（总计）',
    AM121100: '葡萄酒',
    AM121900: '其他酒精饮料',
    AM122000: '烟草',
    AM129000: '其他饮料',
    // 13 其他农产品 [末级为推断]
    AM130000: '其他农产品（总计）',
    // 14 农业总产出
    AM140000: '农业产出价格指数（总计）',
    AM141000: '农业总产出（基准）'
  }
  const hasEuroPriceIndex = computed(() => (props.data.extended?.euroPriceIndex?.length ?? 0) > 0)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const euroPriceIndexOption = computed((): any => {
    const items = props.data.extended?.euroPriceIndex
    if (!items?.length) return null
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const periods = [...new Set(items.map((d: any) => d.period))].sort()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const categories = [...new Set(items.map((d: any) => d.item))]
    const series = categories.map((cat) => ({
      name: EURO_PRICE_ITEM_ZH[cat] || cat,
      data: periods
        .map((p) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          const item = items.find((i: any) => i.period === p && i.item === cat)
          return item ? { date: p, value: item.value } : { date: p, value: 0 }
        })
        .filter((d) => d.value !== 0 || periods.indexOf(d.date) === periods.length - 1),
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

  // ── EU 补全：原料奶收购价格（按成员国多线）──
  const hasEuroMilkPrice = computed(() => (props.data.extended?.euroMilkPrice?.length ?? 0) > 0)
  const euroMilkPriceOption = computed(() =>
    buildMultiLineChart(props.data.extended?.euroMilkPrice ?? [], 'EU 原料奶收购价格（按成员国）')
  )
  const euroMilkPriceMeta = {
    frequency: '年度',
    source: 'Eurostat agr_r_milkpr',
    unit: 'EUR/吨',
    updateFrequency: '每月15号左右'
  }

  // ── EU 补全：农作物价格指数（按成员国多线）──
  const hasEuroCropPrice = computed(() => (props.data.extended?.euroCropPrice?.length ?? 0) > 0)
  const euroCropPriceOption = computed(() =>
    buildMultiLineChart(props.data.extended?.euroCropPrice ?? [], 'EU 农作物价格指数（按成员国）')
  )
  const euroCropPriceMeta = {
    frequency: '年度',
    source: 'Eurostat apri_ap_crpouta',
    unit: '指数 (2015=100)',
    updateFrequency: '每月15号左右'
  }

  // ── EU 专属：Agridata 乳制品价格（产品选择器 + 各成员国多线）──
  const agridataDairyGroups = computed(() => props.data.extended?.agridataDairyPrices ?? [])
  const hasAgridataDairy = computed(() => agridataDairyGroups.value.length > 0)
  const currentDairyProduct = ref('')
  const dairySelectOptions = computed(() =>
    agridataDairyGroups.value.map((g) => ({
      value: g.productName,
      label: g.productLabel
    }))
  )
  // 自动选中第一个产品
  watch(
    dairySelectOptions,
    (opts) => {
      if (opts.length > 0 && !opts.find((o) => o.value === currentDairyProduct.value)) {
        currentDairyProduct.value = opts[0].value
      }
    },
    { immediate: true }
  )
  const currentDairyGroup = computed(
    () => agridataDairyGroups.value.find((g) => g.productName === currentDairyProduct.value) ?? null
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
  const agridataRawMilkGroups = computed(() => props.data.extended?.agridataRawMilkPrices ?? [])
  const hasAgridataRawMilk = computed(() => agridataRawMilkGroups.value.length > 0)
  const currentRawMilkProduct = ref('')
  const rawMilkSelectOptions = computed(() =>
    agridataRawMilkGroups.value.map((g) => ({
      value: g.productName,
      label: g.productLabel
    }))
  )
  watch(
    rawMilkSelectOptions,
    (opts) => {
      if (opts.length > 0 && !opts.find((o) => o.value === currentRawMilkProduct.value)) {
        currentRawMilkProduct.value = opts[0].value
      }
    },
    { immediate: true }
  )
  const currentRawMilkGroup = computed(
    () =>
      agridataRawMilkGroups.value.find((g) => g.productName === currentRawMilkProduct.value) ?? null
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

  // 图2/3：贸易流（无过滤条数，series 拼接）
  const hasTrade = computed(() => props.data.trade.mixed.length > 0)
  const tradeMixedOption = computed(() =>
    buildMultiLineChart(
      [
        {
          name: '出口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.exportValue })),
          unit: 'USD'
        },
        {
          name: '进口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.importValue })),
          unit: 'USD'
        }
      ],
      '进出口贸易流'
    )
  )

  const hasNet = computed(() => props.data.trade.netTrade.length > 0)
  const netTradeOption = computed(() => buildDivergingBarChart(props.data.trade.netTrade))

  // 加拿大上游：饲料作物播种面积 + 种子压榨
  const CROP_NAME_MAP: Record<string, string> = {
    Barley: '大麦',
    'Canola (including rapeseed)': '油菜籽（含菜籽）',
    'Corn for grain': '籽粒玉米',
    Soybeans: '大豆'
  }
  const hasCropAcreage = computed(() => (props.data.extended?.canadaCropAcreage?.length ?? 0) > 0)
  const cropAcreageOption = computed(() =>
    buildMultiLineChart(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      (props.data.extended?.canadaCropAcreage ?? []).map((s: any) => ({
        ...s,
        name: CROP_NAME_MAP[s.name] || s.name
      })),
      '饲料作物播种面积'
    )
  )
  const hasSeedCrush = computed(() => (props.data.extended?.canadaSeedCrush?.length ?? 0) > 0)
  const seedCrushOption = computed(() =>
    buildMultiLineChart(props.data.extended?.canadaSeedCrush ?? [], '种子压榨量')
  )
  const canadaUpstreamMeta = {
    frequency: '月度',
    source: 'StatCan',
    unit: '吨',
    updateFrequency: '每月20-25号'
  }

  // ── 各国牛肉产量（production.area，标题已国别化）──
  const hasProductionArea = computed(() =>
    (props.data.production.area ?? []).some((r) => (r.value ?? 0) > 0)
  )
  const productionAreaTitle = computed(() => `${countryZh(props.countryId)}牛肉产量`)
  const productionAreaOption = computed<ReturnType<typeof buildAreaChart>>(() => {
    const area = props.data.production.area ?? []
    return buildAreaChart(area, productionAreaTitle.value)
  })

  // 图表数量（与模板 v-if 条件保持一致：hasXxx + countryId 过滤）
  const chartCount = computed(() => {
    let n = 0
    // 图1：国际价格趋势 — 排除 NZ
    if (hasPriceTrend.value && props.countryId !== 'new_zealand') n++
    // 图1b：EU Agridata 活牛价格堆积图
    if (props.countryId === 'europe' && hasAgridataLivePrices.value) n++
    // 图2：进出口贸易流 — 排除 URU/USA/CAN/AUS/NZ/EU
    if (
      hasTrade.value &&
      props.countryId !== 'uruguay' &&
      props.countryId !== 'usa' &&
      props.countryId !== 'canada' &&
      props.countryId !== 'australia' &&
      props.countryId !== 'new_zealand' &&
      props.countryId !== 'europe'
    )
      n++
    // 图3：净出口额 — 排除 URU/USA/CAN/AUS/NZ/EU
    if (
      hasNet.value &&
      props.countryId !== 'uruguay' &&
      props.countryId !== 'usa' &&
      props.countryId !== 'canada' &&
      props.countryId !== 'australia' &&
      props.countryId !== 'new_zealand' &&
      props.countryId !== 'europe'
    )
      n++
    // 图4：饲料作物播种面积 — Canada only
    if (hasCropAcreage.value) n++
    // 图5：油籽压榨 — Canada only
    if (hasSeedCrush.value) n++
    // EU Tab 补全：Eurostat 价格指数
    if (props.countryId === 'europe' && hasEuroPriceIndex.value) n++
    // EU 补全：原料奶收购价格
    if (props.countryId === 'europe' && hasEuroMilkPrice.value) n++
    // EU 补全：农作物价格指数
    if (props.countryId === 'europe' && hasEuroCropPrice.value) n++
    // 图7：牧区面积 — 所有国家
    if (hasProductionArea.value) n++
    // 图8：地区分解屠宰/产量 — MX/IN/ZA
    if (hasRegionalBreakdown.value) n++
    return n
  })

  // ── 6 国补全：地区分解屠宰/产量 ──
  const hasRegionalBreakdown = computed(
    () => (props.data.extended?.regionalBreakdown?.length ?? 0) > 0
  )
  const regionalBreakdownTitle = computed(() => {
    if (props.countryId === 'mexico') return '墨西哥各州屠宰量'
    if (props.countryId === 'south_africa') return '南非各省屠宰量'
    return '地区分解'
  })
  const regionalBreakdownOption = computed<ReturnType<typeof buildTreemapChart>>(() => {
    const items = props.data.extended?.regionalBreakdown ?? []
    // 按 region 分组，聚合 head
    const regionMap = new Map<string, number>()
    for (const item of items) {
      regionMap.set(item.region, (regionMap.get(item.region) || 0) + item.head)
    }
    const data = [...regionMap.entries()]
      .map(([name, value]) => ({ name: t(name), value: Math.round(value / 1000) }))
      .sort((a, b) => b.value - a.value)
    return buildTreemapChart(data, regionalBreakdownTitle.value)
  })
  const regionalBreakdownMeta = computed(() => ({
    frequency: '累计',
    source:
      props.countryId === 'mexico'
        ? 'SENASICA'
        : props.countryId === 'south_africa'
          ? 'DAFF'
          : '本国统计',
    unit: '千头',
    updateFrequency: '一次性（累计快照）'
  }))
</script>

<style scoped lang="scss">
  .cgv2-cs-upstream {
    // CRITICAL: contents 让子卡片直接进入父 grid，不影响 2 列布局
    display: contents;
  }

  .cgv2-cs-upstream__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
