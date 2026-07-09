<template>
  <div class="cgv2-cs-midstream">
    <template v-for="c in cards" :key="c.k">
      <ChartTableCard v-if="c.has" :title="c.t" :option="c.o.value" :meta="c.m" :loading="loading" :height="c.h" class="cgv2-cs-midstream__card" />
      <div v-else-if="c.e" class="cgv2-cs-midstream__empty-cell"><CountryEmptyState :variant="c.e.v" :meta="c.e.m" /></div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryMidstreamSection — 中游段（屠宰/产量/存栏）29 张（5+13+11）
   * 用单一 cards 数组驱动渲染，控制 200 行以内
   */
  defineOptions({ name: 'CountryMidstreamSection' })
  import { computed, type ComputedRef } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildAreaChart, buildDualAxisChart, buildDualLineChart, buildStackedBarChart, buildMultiLineChart, buildGlobalBarOption } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<CountrySectionProps>()

  // 翻译
  const T: Record<string, string> = {
    Vaquillonas: '育成母牛', Vacas: '母牛', Novillitos: '小阉牛', Novillos: '育肥阉牛', Toros: '公牛', Terneros: '犊牛',
    'Cattle (excl. calves)': '大牛（不含犊牛）', Calves: '犊牛', Todas: '所有物种', Bovinos: '牛',
    'New South Wales': '新南威尔士州', 'Western Australia': '西澳大利亚州', Queensland: '昆士兰州', 'South Australia': '南澳大利亚州', Victoria: '维多利亚州', Tasmania: '塔斯马尼亚州', 'Northern Territory': '北领地', 'Australian Capital Territory': '澳大利亚首都领地',
    Steer: '阉公牛', Heifer: '小母牛', Cow: '母牛', Bull: '公牛', Calf: '犊牛', 'Bobby Veal': '小牛肉', 'Total Beef': '牛总计',
    牛肉总计: '牛肉总计', 犊牛肉: '犊牛肉', 小牛肉: '小牛肉', 青年牛肉: '青年牛肉', 成年牛肉: '成年牛肉', 骟牛: '骟牛', 公牛: '公牛', 母牛: '母牛', 小母牛: '小母牛',
    Northeast: '东北部', 'Lake States': '湖区诸州', 'Corn Belt': '玉米带', 'Northern Plains': '北部平原', Appalachia: '阿巴拉契亚', Southeast: '东南部', 'Delta States': '三角洲诸州', 'Southern Plains': '南部平原', 'Mountain Region': '山区', 'West Coast': '西海岸', 'Alaska and Hawaii': '阿拉斯加和夏威夷', 'Other States': '其他州',
    'Cattle for slaughter [11111111]': '屠宰用牛', 'Cattle for feeding [11111112]': '育肥用牛', 'Cows for slaughter [111111111]': '屠宰用母牛', 'Steers for slaughter [111111113]': '屠宰用阉公牛', 'Heifers for slaughter [111111114]': '屠宰用小母牛', 'Steers for feeding [111111121]': '育肥用阉公牛', 'Heifers for feeding [111111122]': '育肥用小母牛', 'Unprocessed milk from bovine [11612111]': '原料奶（牛乳）',
    // URU 屠宰场 Top 20
    'FRIGORIFICO TACUAREMBO S A': '塔夸伦博肉联厂', 'FRIGORIFICO LAS PIEDRAS S A': '拉斯彼德拉斯肉联厂', 'FRIGORIFICO CANELONES S A': '卡内洛内斯肉联厂', 'FRIGORIFICO SAN JACINTO NIREA S A': '圣哈辛托肉联厂', 'FRIGORIFICO SAN JACINTO NIREA S': '圣哈辛托肉联厂', 'FRIGORIFICO CARRASCO S A': '卡拉斯科肉联厂', 'ONTILCOR SOCIEDAD ANONIMA': '昂蒂尔科公司', 'PULSA SA': '普尔萨公司', 'ESTABLECIMIENTOS COLONIA S A': '科洛尼亚屠宰场', 'CLEDINOR S A': '克莱迪诺公司', 'CHIADEL S A': '奇亚德尔公司', 'SAREL S.A.': '萨雷尔公司', 'HENIL S A': '赫尼尔公司', 'OFERAN S.A.': '奥弗兰公司', 'BAMIDAL SOCIEDAD ANONIMA': '巴米达尔公司', 'HALMON SA': '哈尔蒙公司', 'BERDICK S.A.': '伯迪克公司', 'DESPRO S A': '德普罗公司', 'CARDAMA SA': '卡尔达玛公司', 'FRIGOCERRO SOCIEDAD ANONIMA': '塞罗肉联厂', 'SUCESION CARLOS SCHNECK S.A.': '卡洛斯·施内克公司',
    // URU 月度牛只体重（9 类 + 1 表头）
    'Novillo 2 4d': '2-4 牙公牛', 'Novillo 6d': '6 牙公牛', 'Novillo 8d': '8 牙公牛', 'Novillo dl': 'DL 公牛', 'Categoría': '类别',
    // URU 部门（省 — 全 19 省）
    Artigas: '阿蒂加斯', 'Canelones': '卡内洛内斯', 'Cerro Largo': '塞罗拉尔戈', 'Colonia': '科洛尼亚', 'Depto': '部门', Durazno: '杜拉斯诺', Flores: '弗洛雷斯', Florida: '佛罗里达', Lavalleja: '拉瓦列哈', Maldonado: '马尔多纳多', Montevideo: '蒙得维的亚', 'Paysandú': '派桑杜', Rivera: '里韦拉', Rocha: '罗查', 'Río Negro': '内格罗河', Salto: '萨尔托', 'San José': '圣何塞', Soriano: '索里亚诺', 'Tacuarembó': '塔夸伦博', 'Treinta y Tres': '特恩塔-特雷斯',
    // URU 部门（省 — 团队指定的 10 个常用别名）
    MONTEVIDEO: '蒙得维的亚', CANELONES: '卡内洛内斯', 'SAN JOSE': '圣何塞', COLONIA: '科洛尼亚', PAYSANDU: '派桑杜', SALTO: '萨尔托', 'RIO NEGRO': '内格罗河', SORIANO: '索里亚诺', TACUAREMBO: '塔夸伦博', DURAZNO: '杜拉斯诺',
    // USA usda_dairy_milk_prod（5 条）
    'Milk production': '牛奶产量', 'Milk per cow': '单头产奶量', 'Milk cow': '奶用母牛', 'Replacement cow price': '替换母牛价格', '16-percent protein feed value': '16% 蛋白饲料价值',
    // USA usda_dairy_situation（10 个 category + 23 个 data_item）
    'Consumer Price Indexes': '消费价格指数', 'Dairy product output': '奶制品产量', 'Domestic disappearance': '国内消费', 'Ending stocks': '期末库存', Exports: '出口', Imports: '进口', 'Milk prices': '牛奶价格', 'Oceania export prices': '大洋洲出口价格', 'Wholesale dairy product prices': '奶制品批发价格',
    'All food': '所有食品', 'All milk (at average milk-fat test)': '所有牛奶（按平均乳脂率）', 'All products': '所有产品', 'All products (milk equivalent milk-fat basis)': '所有产品（乳脂当量）', 'All products (milk equivalent skim-solids basis)': '所有产品（脱脂固体当量）', 'American cheese': '美式奶酪', Butter: '黄油', 'Cheddar cheese, 40-pound blocks': '切达奶酪 40 磅块装', 'Cheddar cheese, 500-pound barrels': '切达奶酪 500 磅桶装', Cheese: '奶酪', 'Class III (cheese milk) 3.5% milk fat': 'III 类（奶酪奶）3.5% 乳脂', 'Class IV (butter-powder milk) 3.5% milk fat': 'IV 类（黄油奶粉奶）3.5% 乳脂', 'Dairy products': '奶制品', 'Dry skim milk products': '脱脂奶粉产品', 'Dry whey': '干乳清', 'Fluid milk': '液态奶', 'Frozen products': '冷冻产品', 'Milk cows': '奶用母牛', 'Nonfat dry milk': '脱脂奶粉', 'Other-than-American cheese': '非美式奶酪', Production: '产量', 'Skim milk powder': '脱脂奶粉',
    // USA usda_feeder_supply（22 条 attribute_desc）
    'Feeder cattle outside feedlots on Apr 1': '4月1日育肥栏外存栏', 'Feeder cattle outside feedlots on Jan 1': '1月1日育肥栏外存栏', 'Feeder cattle outside feedlots on Jul 1': '7月1日育肥栏外存栏', 'Feeder cattle outside feedlots on Oct 1': '10月1日育肥栏外存栏',
    'On farms Jan 1: Calves under 500 lbs': '1月1日农场 500磅以下犊牛', 'On farms Jan 1: Heifers 500 lbs and over': '1月1日农场 500磅以上小母牛', 'On farms Jan 1: Steers 500 lbs and over': '1月1日农场 500磅以上阉公牛', 'On farms Jan 1: Total': '1月1日农场 合计',
    'On farms Jul 1: Calves under 500 lbs': '7月1日农场 500磅以下犊牛', 'On farms Jul 1: Heifers 500 lbs and over': '7月1日农场 500磅以上小母牛', 'On farms Jul 1: Steers 500 lbs and over': '7月1日农场 500磅以上阉公牛', 'On farms Jul 1: Total': '7月1日农场 合计',
    'On feed Apr 1: Total': '4月1日在栏育肥牛 合计', 'On feed Jan 1: Total': '1月1日在栏育肥牛 合计', 'On feed Jul 1: Total': '7月1日在栏育肥牛 合计', 'On feed Oct 1: Total': '10月1日在栏育肥牛 合计',
    'Slaughter Jan-Mar: Calves': '1-3月屠宰 犊牛', 'Slaughter Jan-Mar: Steers & heifers': '1-3月屠宰 阉牛小母牛', 'Slaughter Jan-Mar: Total': '1-3月屠宰 合计',
    'Slaughter Jul-Sep: Calves': '7-9月屠宰 犊牛', 'Slaughter Jul-Sep: Steers & heifers': '7-9月屠宰 阉牛小母牛', 'Slaughter Jul-Sep: Total': '7-9月屠宰 合计',
    // USA usda_wholesale_prices / usda_meat_stats commodity_desc（只保留牛：Beef + Veal）
    Beef: '牛肉', Veal: '小牛肉', Cattle: '牛',
    Steers: '阉公牛', Heifers: '小母牛', Cows: '母牛', 'Beef cows': '肉用母牛', 'Dairy cows': '奶用母牛',
    'Bulls and stags': '公牛与阉鹿',
    'Total red meat': '红肉合计', 'Total red meat and poultry': '红肉和禽肉合计',
    // USA usda_cattle_feeding attribute_desc（20 项）
    'Expenses: 750 pound feeder steer': '开支: 750磅育肥阉公牛',
    'Expenses: Total feed, handling, and management charge': '开支: 饲料/管理/手续费合计',
    'Expenses: Interest on feeder and 1/2 feed': '开支: 育肥牛与半数饲料利息',
    'Expenses: Death loss (1 percent of purchase)': '开支: 死淘损失（购入价 1%）',
    Marketing: '营销', 'Expenses: Total expenses': '开支: 合计',
    'Selling price required to cover: Feed and feeder cost': '售价需覆盖: 饲料+育肥牛成本',
    'Selling price required to cover: All costs': '售价需覆盖: 全部成本',
    'Selling price required to cover: Selling price': '售价需覆盖: 售价',
    'Selling price required to cover: Net margin': '售价需覆盖: 净利润',
    'Cost per 100 pounds gain: Variable cost less interest': '每 100 磅增重成本: 不含利息变动成本',
    'Cost per 100 pounds gain: Feed costs': '每 100 磅增重成本: 饲料成本',
    'Cost per 100 pounds gain: Total costs': '每 100 磅增重成本: 合计',
    'Prices: Choice feeder steer 750-800 pounds': '价格: 优级 750-800 磅育肥阉公牛',
    'Prices: Feed, Prices, High Plains Milo': '价格: 高平原小米',
    'Prices: Feed, Prices, High Plains Corn': '价格: 高平原玉米',
    'Prices: Feed, Prices, High Plains Wheat': '价格: 高平原小麦',
    'Prices: Cottonseed meal (41 percent)': '价格: 棉籽粕（41% 蛋白）',
    'Prices: Alfalfa hay': '价格: 苜蓿干草',
    'Prices: Interest, annual rate': '价格: 利率（年化）',
    // USA usda_heifers_herd attribute_desc（24 项）
    'Jan 1 cow inventory': '1月1日 母牛存栏',
    'Intended herd replacements Jan 1': '1月1日 计划补充母牛',
    'Total disappearance Jan–June': '1-6月 净减少',
    'July 1 cow inventory': '7月1日 母牛存栏',
    'Heifers entering the herd Jan–June': '1-6月 入群小母牛',
    'Percent entering Jan-June': '1-6月 入群比例',
    'Intended herd replacements July 1': '7月1日 计划补充母牛',
    'Total disappearance July–Dec': '7-12月 净减少',
    'Entering cow inventory following year': '次年入群母牛存栏',
    'Jan. 1 Heifers entering the herd July–Dec': '1月1日 7-12月入群小母牛',
    'Percent entering July-Dec': '7-12月 入群比例',
    'Cattle and calves': '牛与犊牛',
    'Cows and heifers that have calved - Total': '已产犊母牛与小母牛 - 合计',
    'Cows and heifers that have calved - Beef cows': '已产犊肉用母牛',
    'Cows and heifers that have calved - Milk cows': '已产犊奶用母牛',
    'Heifers over 500 pounds Total': '500 磅以上小母牛 - 合计',
    'Heifers over 500 pounds For beef cow replacement': '500 磅以上小母牛 - 肉用母牛替换',
    'Heifers over 500 pounds For milk cow replacement': '500 磅以上小母牛 - 奶用母牛替换',
    'Heifers over 500 pounds Other heifers': '500 磅以上小母牛 - 其他',
    'Steers over 500 pounds': '500 磅以上阉公牛',
    'Bulls over 500 pounds': '500 磅以上公牛',
    'Calves under 500 pounds': '500 磅以下犊牛',
    'Calf crop: Jan-June': '1-6月 产犊',
    'Calf crop: July-Dec': '7-12月 产犊',
    // USA usda_meat_supply beef attribute_desc（11 项；Imports/Exports 已在第 44 行；新增 9 项）
    'Commercial Production': '商品产量', 'Disappearance Per Capita': '人均消费', 'Farm Production': '农场产量',
    'Beginning Stocks': '期初库存', 'Ending Stocks': '期末库存',
    'Total Disappearance': '总消费', 'Total Production': '总产量', 'Total Supply': '总供应',
    'U.S. Population': '美国人口'
  }
  const t = (s: string) => T[s] || s

  // 元数据
  const M = {
    UY: { frequency: '月度', source: 'INAC', unit: '头' },
    UYW: { frequency: '月度', source: 'INAC', unit: 'kg/%' },
    USAW: { frequency: '月度', source: 'USDA', unit: 'USD/cwt' }, USAM: { frequency: '月度', source: 'USDA', unit: '百万磅' },
    USAF: { frequency: '年度', source: 'USDA', unit: '美元' }, USAI: { frequency: '年度', source: 'USDA', unit: '千头' },
    USAD: { frequency: '年度', source: 'USDA', unit: '数量' }, USAFE: { frequency: '年度', source: 'USDA', unit: '千头' },
    CA: { frequency: '月度', source: 'StatCan', unit: 'CAD' },
    AUSM: { frequency: '季度', source: 'MLA', unit: '吨' }, AUSP: { frequency: '季度', source: 'ABS', unit: '指数' },
    NZ: { frequency: '周度', source: 'NZ MPI', unit: '头' },
    EUM: { frequency: '月度', source: 'Eurostat', unit: '吨' }, EUMK: { frequency: '年度', source: 'Eurostat', unit: '千吨' }
  }

  // 复用 helper
  const groupBy = <K extends string, T, V>(arr: T[], key: (x: T) => K, val: (x: T) => V): Map<K, V[]> => {
    const m = new Map<K, V[]>()
    for (const x of arr) { const k = key(x); if (!m.has(k)) m.set(k, []); m.get(k)!.push(val(x)) }
    return m
  }
  const groupStack = (arr: { date: string }[], k: (x: any) => string, v: (x: any) => number) => {
    const m: Record<string, Record<string, number>> = {}
    for (const r of arr as any[]) { m[r.date] ||= {}; m[r.date][k(r)] = (m[r.date][k(r)] || 0) + v(r) }
    return Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
  }

  // 29 个图的 option（统一格式 { has, e, t, m, h, o }）
  const cards = computed(() => {
    const d = props.data
    const c = (k: keyof typeof d.extended): boolean => (d.extended[k] as any[]).length > 0
    const o: Array<{ k: string; has: boolean; t: string; m: any; h: string; o: ComputedRef<any>; e?: { v: 'db-missing' | 'source-uncovered' | 'cross-source' | 'insufficient-data'; m: any } }> = []
    // 基础 5（U2 存栏：URU 永空 → 仅在有数据时渲染）
    o.push({ k: 'b1', has: d.overview.slaughterProduction.length > 0, t: '屠宰量与产量', m: d.overview.slaughterProductionMeta, h: '360px', o: computed(() => { const sp = d.overview.slaughterProduction; return buildDualAxisChart(sp.map((r) => ({ date: r.date, value: r.slaughter })), sp.map((r) => ({ date: r.date, value: r.production })), '屠宰量（万头）', '产量（万头）') }) })
    if (d.overview.inventory.length > 0) {
      o.push({ k: 'b2', has: true, t: '存栏趋势', m: d.overview.inventoryMeta, h: '360px', o: computed(() => buildAreaChart(d.overview.inventory.map((r) => ({ date: r.date, value: r.inventory })), '存栏趋势')) })
    }
    o.push({ k: 'b3', has: d.production.stacked.length > 0, t: '分类屠宰量', m: d.production.stackedMeta, h: '360px', o: computed(() => buildStackedBarChart(d.production.stacked.map((r) => ({ date: r.date, categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v])) })))), e: { v: 'db-missing', m: { country: props.countryId, section: 'midstream', field: 'production.stacked' } } })
    o.push({ k: 'b4', has: d.production.area.length > 0, t: '产量趋势', m: d.production.areaMeta, h: '360px', o: computed(() => buildAreaChart(d.production.area, '产量趋势')) })
    o.push({ k: 'b5', has: d.production.dualLine.length >= 1, t: d.production.dualLine.length === 3 ? '屠宰量 / 产量 / 存栏量（三线对比）' : d.production.dualLine.length === 2 ? `${d.production.dualLine[0].name} / ${d.production.dualLine[1].name}（双线对比）` : `${d.production.dualLine[0]?.name || '屠宰量'}（单指标）`, m: d.production.dualLineMeta, h: '360px', o: computed(() => { const dl = d.production.dualLine; if (dl.length === 0) return {}; if (dl.length === 1) return buildDualLineChart(dl[0], { name: '', data: [] }); if (dl.length === 2) return buildDualLineChart(dl[0], dl[1]); return buildMultiLineChart(dl.map((s) => ({ name: s.name, data: s.data, unit: '头' })), '屠宰量/产量/存栏量') }) })
    // URU 12 张：所有图统一 360px（高度对齐 → 2 量一行视觉整齐）
    o.push({ k: 'u1', has: c('slaughterByAge'), t: '屠宰按牛只类型（育肥阉牛/母牛/犊牛/公牛/育成母牛）', m: M.UY, h: '360px', o: computed(() => { const m = groupBy(d.extended.slaughterByAge, (r) => t(r.category), (r) => ({ date: r.date, value: r.head })); const s = []; for (const [cat, dd] of m) s.push({ name: cat, data: dd, unit: '头' }); return buildMultiLineChart(s.slice(0, 5), '屠宰按牛只类型') }) })
    o.push({ k: 'u2', has: c('slaughterByEspecie'), t: '屠宰按物种（Bovinos，含上年对比）', m: M.UY, h: '360px', o: computed(() => { const a = groupBy(d.extended.slaughterByEspecie, (r) => t(r.category), (r) => ({ date: r.date, value: r.cabezas })); const b = groupBy(d.extended.slaughterByEspecie, (r) => t(r.category), (r) => ({ date: r.date, value: r.cabezas_py })); const s = []; for (const [k, dd] of a) s.push({ name: k, data: dd, unit: '头' }); for (const [k, dd] of b) s.push({ name: `${k}（上年）`, data: dd, unit: '头' }); return buildMultiLineChart(s.slice(0, 6), '屠宰按物种（Bovinos，含上年对比）') }) })
    o.push({ k: 'u3', has: c('pesoCategoria'), t: '屠宰按重量与出肉率（Bovinos 按类别）', m: M.UYW, h: '360px', o: computed(() => { const it = d.extended.pesoCategoria; const m = groupBy(it, (r) => t(r.category), (r) => ({ date: r.date, value: r.kgPie })); const s: { name: string; data: { date: string; value: number }[]; unit: string }[] = []; for (const [c, dd] of m) s.push({ name: `${c} 活重`, data: dd, unit: 'kg' }); return buildDualAxisChart(s[0]?.data || [], it.map((r) => ({ date: r.date, value: r.yield })), '活重 kg', '出肉率 %') }) })
    o.push({ k: 'u4', has: c('slaughterByEstablishment'), t: '屠宰按屠宰场 Top 15（牛，月度堆叠头数）', m: M.UY, h: '360px', o: computed(() => { const data = d.extended.slaughterByEstablishment; if (!data.length) return {}; return buildStackedBarChart(data.map((r) => ({ date: r.date, categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v])) })), { frequency: '月度', source: 'INAC', unit: '头' }) }) })
    o.push({ k: 'u5', has: c('slaughterByEstablecimientoMes'), t: '屠宰场月度屠宰量（牛，堆叠 Top10）', m: M.UY, h: '360px', o: computed(() => buildStackedBarChart(groupStack(d.extended.slaughterByEstablecimientoMes, (r) => r.establishment, (r) => r.cabezas))) })
    o.push({ k: 'u6', has: c('pesoEspecie'), t: '屠宰按物种×重量（Bovinos 活重 kg）', m: M.UYW, h: '360px', o: computed(() => { const m = groupBy(d.extended.pesoEspecie, (r) => t(r.species), (r) => ({ date: r.date, value: r.kgPie })); const s = []; for (const [sp, dd] of m) s.push({ name: `${sp} 活重`, data: dd, unit: 'kg' }); return buildMultiLineChart(s.slice(0, 4), '屠宰按物种×重量（Bovinos 活重 kg）') }) })
    o.push({ k: 'u7', has: c('slaughterSerieFaena'), t: '屠宰序列（牛，按屠宰场×月）', m: M.UY, h: '360px', o: computed(() => buildStackedBarChart(groupStack(d.extended.slaughterSerieFaena, (r) => r.establishment, (r) => r.total))) })
    o.push({ k: 'u8', has: c('monthlyWeightsBovinos'), t: '月度牛只体重（按牙齿分类，活重 kg）', m: M.UYW, h: '360px', o: computed(() => { const m = groupBy(d.extended.monthlyWeightsBovinos, (r) => t(r.category), (r) => ({ date: r.date, value: r.liveWeight })); const s = []; for (const [c, dd] of m) s.push({ name: `${c} 活重`, data: dd, unit: 'kg' }); return buildMultiLineChart(s.slice(0, 6), '月度牛只体重（按牙齿分类，活重 kg）') }) })
    o.push({ k: 'u9', has: c('weeklySlaughterBovinos'), t: '周度屠宰（牛，按5类：育肥阉牛/母牛/育成母牛/犊牛/公牛）', m: M.UY, h: '360px', o: computed(() => { const k: { [k: string]: { name: string; data: { date: string; value: number }[]; unit: string } } = { novillos: { name: t('Novillos'), data: [], unit: '头' }, vacas: { name: t('Vacas'), data: [], unit: '头' }, vaquillonas: { name: t('Vaquillonas'), data: [], unit: '头' }, terneros: { name: t('Terneros'), data: [], unit: '头' }, toros: { name: t('Toros'), data: [], unit: '头' } }; for (const r of d.extended.weeklySlaughterBovinos) { for (const kk of Object.keys(k)) k[kk].data.push({ date: r.date, value: (r as any)[kk] }) } return buildMultiLineChart(Object.values(k), '周度屠宰（牛，按5类）') }) })
    // u10 删除：与 CountryDressingExplorer 重复（同一数据源 dcp3_bdd）。保留更完整的 DressingExplorer。
    // 之前 u10 走的是 grafico 老快照（2013-2014），DressingExplorer 走 dcp3_bdd（2013-2026）—— 重复且不完整
    // u12 删除：周度屠宰（Ovinos 5 类）错误使用了 weeklySlaughterBovinos（牛）数据源
    // 真正的 Ovinos 数据在 inac_weekly_slaughter_ovinos（1126 行 2005-至今），但当前 types 未接入
    // 暂删除避免显示牛数据误导用户
    o.push({ k: 'u11', has: c('annualSlaughterByDept'), t: '年度屠宰按部门（牛，19 省 Top10）', m: M.UY, h: '360px', o: computed(() => { const dep: Record<string, number> = {}; for (const r of d.extended.annualSlaughterByDept) dep[r.department] = (dep[r.department] || 0) + r.head; const top10 = Object.entries(dep).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([d2]) => d2); const m: Record<string, Record<string, number>> = {}; for (const r of d.extended.annualSlaughterByDept) { if (!top10.includes(r.department)) continue; m[r.date] ||= {}; m[r.date][r.department] = (m[r.date][r.department] || 0) + r.head } return buildStackedBarChart(Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))) }) })
    // USA 4 + 3
    o.push({ k: 'a1', has: c('wholesalePrices'), t: '批发价多线（Beef/Veal）', m: M.USAW, h: '360px', o: computed(() => buildMultiLineChart(d.extended.wholesalePrices.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })), '批发价多线（Beef/Veal）')) })
    o.push({ k: 'a2', has: c('meatStats'), t: '冷库库存（Beef）', m: M.USAM, h: '360px', o: computed(() => buildMultiLineChart(d.extended.meatStats.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })), '冷库库存（Beef）')) })
    o.push({ k: 'a3', has: c('cattleFeeding'), t: '育肥成本（High Plains）', m: M.USAF, h: '360px', o: computed(() => buildMultiLineChart(d.extended.cattleFeeding.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })), '育肥成本（High Plains）')) })
    o.push({ k: 'a4', has: c('heifersHerd'), t: '1月1日牛只存栏（按类目）', m: M.USAI, h: '360px', o: computed(() => { const m = groupBy(d.extended.heifersHerd, (r) => t(r.attribute), (r) => ({ date: r.date, value: r.value })); const s = []; for (const [a, dd] of m) s.push({ name: a, data: dd, unit: '千头' }); return buildMultiLineChart(s.slice(0, 6), '1月1日牛只存栏（按类目）') }) })
    o.push({ k: 'a5', has: c('dairyMilkProd'), t: '奶业多指标（5 项）', m: M.USAD, h: '360px', o: computed(() => { const m = groupBy(d.extended.dairyMilkProd, (r) => t(r.dataItem), (r) => ({ date: r.date, value: r.value })); const s = []; for (const [i, dd] of m) s.push({ name: i, data: dd, unit: '数量' }); return buildMultiLineChart(s.slice(0, 5), '奶业多指标（5 项）') }) })
    o.push({ k: 'a6', has: c('dairySituation'), t: '奶业状况（多指标）', m: M.USAD, h: '360px', o: computed(() => { const m = groupBy(d.extended.dairySituation, (r) => `${t(r.category)} / ${t(r.dataItem)}`, (r) => ({ date: r.date, value: r.value })); const s = []; for (const [k, dd] of m) s.push({ name: k, data: dd, unit: '数量' }); return buildMultiLineChart(s.slice(0, 8), '奶业状况（多指标）') }) })
    o.push({ k: 'a7', has: c('feederSupply'), t: '育肥牛供给（16 项）', m: M.USAFE, h: '360px', o: computed(() => { const m = groupBy(d.extended.feederSupply, (r) => t(r.attribute), (r) => ({ date: r.date, value: r.value })); const s = []; for (const [a, dd] of m) s.push({ name: a, data: dd, unit: '千头' }); return buildMultiLineChart(s.slice(0, 6), '育肥牛供给（16 项）') }) })
    // CAN / AUS / NZ / EU
    o.push({ k: 'ca1', has: c('farmPrices'), t: '农场产品价格（10 省平均，CAD/百公斤）', m: M.CA, h: '360px', o: computed(() => buildMultiLineChart(d.extended.farmPrices.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })), '农场产品价格（10 省平均，CAD/百公斤）')) })
    o.push({ k: 'au1', has: c('stateMeatProd'), t: '州肉品产量（Beef）', m: M.AUSM, h: '360px', o: computed(() => { const m: Record<string, Record<string, number>> = {}; for (const r of d.extended.stateMeatProd) { m[r.date] ||= {}; const s = t(r.state); m[r.date][s] = (m[r.date][s] || 0) + r.value } return buildStackedBarChart(Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))) }) })
    o.push({ k: 'au2', has: c('ausExportPriceIdx'), t: '出口价格指数（多指标）', m: M.AUSP, h: '360px', o: computed(() => { const m = groupBy(d.extended.ausExportPriceIdx, (r) => t(r.index), (r) => ({ date: r.date, value: r.value })); const s = []; for (const [i, dd] of m) s.push({ name: i, data: dd, unit: '指数' }); return buildMultiLineChart(s.slice(0, 6), '出口价格指数（多指标）') }) })
    o.push({ k: 'nz1', has: c('nzSlaughterByType'), t: '周度屠宰（按类型）', m: M.NZ, h: '360px', o: computed(() => { const m = groupBy(d.extended.nzSlaughterByType, (r) => r.type, (r) => ({ date: r.date, value: r.thisperiod })); const s = []; for (const [k, dd] of m) s.push({ name: t(k), data: dd, unit: '头' }); return buildMultiLineChart(s.slice(0, 6), '周度屠宰（按类型）') }) })
    o.push({ k: 'eu1', has: c('euroMeatProd'), t: '肉品产量（多指标）', m: M.EUM, h: '360px', o: computed(() => { const m = groupBy(d.extended.euroMeatProd, (r) => r.meat, (r) => ({ date: r.date, value: r.value })); const s = []; for (const [k, dd] of m) s.push({ name: t(k), data: dd, unit: '吨' }); return buildMultiLineChart(s.slice(0, 6), '肉品产量（多指标）') }) })
    o.push({ k: 'eu2', has: c('euroMilk'), t: '牛奶产量（多品类）', m: M.EUMK, h: '360px', o: computed(() => { const m = groupBy(d.extended.euroMilk, (r) => r.product, (r) => ({ date: r.date, value: r.value })); const s = []; for (const [k, dd] of m) s.push({ name: t(k), data: dd, unit: '千吨' }); return buildMultiLineChart(s.slice(0, 6), '牛奶产量（多品类）') }) })
    // 5 国全量补全（2026-07-09）
    o.push({ k: 'a8', has: c('usaSlaughterByYear'), t: 'USA 屠宰按年（按 attribute）', m: M.USAW, h: '360px', o: computed(() => buildStackedBarChart(d.extended.usaSlaughterByYear.map((r) => ({ date: r.date, categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v])) })), { frequency: '年度', source: 'USDA', unit: '头' })) })
    o.push({ k: 'au3', has: c('ausSlaughterVsMeat'), t: 'AUS 屠宰量 vs 肉产量（双轴）', m: M.AUSM, h: '400px', o: computed(() => buildDualAxisChart(d.extended.ausSlaughterVsMeat.slaughter.data, d.extended.ausSlaughterVsMeat.production.data, '屠宰量（头）', '肉产量（吨）')) })
    o.push({ k: 'nz2', has: c('nzSlaughterByTypeAndArea'), t: 'NZL 周度屠宰（按类型）', m: M.NZ, h: '360px', o: computed(() => buildStackedBarChart(d.extended.nzSlaughterByTypeAndArea.map((r) => ({ date: r.date, categories: r.categories })), { frequency: '周度', source: 'NZ MPI', unit: '头' })) })
    o.push({ k: 'eu3', has: c('euroCattleHerdsV1'), t: 'EU 牛存栏 v1（25 国 · 按年）', m: M.EUM, h: '400px', o: computed(() => buildStackedBarChart(d.extended.euroCattleHerdsV1.map((r) => ({ date: r.date, categories: r.categories })), { frequency: '年度', source: 'Eurostat', unit: '头' })) })
    // AUS 数据补全（2026-07-09 20:36）
    o.push({ k: 'au4', has: c('slaughterByAge') && d.extended.slaughterByAge.length > 0 && props.countryId === 'australia', t: 'AUS 屠宰按牛只类型（4 类）', m: M.AUSM, h: '360px', o: computed(() => { const m = groupBy(d.extended.slaughterByAge, (r) => t(r.category), (r) => ({ date: r.date, value: r.head })); const s = []; for (const [k, dd] of m) s.push({ name: k, data: dd, unit: '头' }); return buildMultiLineChart(s, 'AUS 屠宰按牛只类型') }) })
    o.push({ k: 'au5', has: (d.midstream.inventoryByCountry?.length ?? 0) > 0 && props.countryId === 'australia', t: 'AUS 屠宰按州（9 州 Cattle (excl. calves)）', m: M.AUSM, h: '400px', o: computed(() => { const m: Record<string, Record<string, number>> = {}; for (const r of (d.midstream.inventoryByCountry ?? [])) { m[r.date] ||= {}; const s = t(r.geo); m[r.date][s] = (m[r.date][s] || 0) + r.head } return buildStackedBarChart(Object.entries(m).map(([date, cats]) => ({ date, categories: cats })), { frequency: '季度', source: 'MLA', unit: '头' }) }) })
    return o
  })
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
