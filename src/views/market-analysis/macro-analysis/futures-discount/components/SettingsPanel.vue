<template>
  <ElDrawer
    v-model="localVisible"
    title="参数配置"
    size="520px"
    direction="rtl"
    :before-close="handleClose"
  >
    <div class="fd-settings-wrapper">
      <div class="fd-settings-body">
        <ElCollapse v-model="activeCollapse">
          <!-- 期货数据选择 -->
          <ElCollapseItem name="futures" title="期货数据选择">
            <div class="fd-form-grid">
              <!-- 数据来源已固定为必孚数据/牧集数据/阿巴圭，隐藏筛选项 -->
              <!-- <div class="fd-form-item">
                <label>数据来源</label>
                <ElSelect
                  v-model="store.futuresDataSources"
                  placeholder="全部"
                  size="small"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  clearable
                  @change="onFuturesDataSourceChange"
                >
                  <ElOption v-for="s in futuresDataSources" :key="s" :label="s" :value="s" />
                </ElSelect>
              </div> -->
              <div class="fd-form-item">
                <label>产地</label>
                <ElSelect
                  v-model="store.futuresOrigin"
                  placeholder="请选择产地"
                  size="small"
                  filterable
                  clearable
                  @change="onFuturesOriginChange"
                >
                  <ElOption v-for="o in futuresOrigins" :key="o" :label="o" :value="o" />
                </ElSelect>
              </div>
              <div class="fd-form-item">
                <label>部位</label>
                <ElSelect
                  v-model="store.futuresPart"
                  placeholder="请先选产地"
                  size="small"
                  filterable
                  clearable
                  :disabled="!store.futuresOrigin"
                >
                  <ElOption
                    v-for="g in futuresPartGroups"
                    :key="g.standard"
                    :label="g.standard"
                    :value="g.standard"
                  />
                </ElSelect>
              </div>
              <div class="fd-form-item">
                <label>取价百分位</label>
                <ElSelect v-model="store.futuresPercentile" size="small">
                  <ElOption
                    v-for="opt in PERCENTILE_OPTIONS"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </ElSelect>
              </div>
            </div>
          </ElCollapseItem>

          <!-- 现货数据选择 -->
          <ElCollapseItem name="spot" title="现货数据选择">
            <div class="fd-form-grid">
              <!-- 数据来源已固定为必孚数据/牧集数据/阿巴圭，隐藏筛选项 -->
              <!-- <div class="fd-form-item">
                <label>数据来源</label>
                <ElSelect
                  v-model="store.spotDataSources"
                  placeholder="全部"
                  size="small"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  clearable
                  @change="onSpotDataSourceChange"
                >
                  <ElOption v-for="s in spotDataSources" :key="s" :label="s" :value="s" />
                </ElSelect>
              </div> -->
              <div class="fd-form-item">
                <label>产地</label>
                <ElSelect
                  v-model="store.spotOrigin"
                  placeholder="请选择产地"
                  size="small"
                  filterable
                  clearable
                  @change="onSpotOriginChange"
                >
                  <ElOption
                    v-for="o in spotOrigins"
                    :key="o"
                    :label="o"
                    :value="o"
                    :disabled="!spotOriginEnabled(o)"
                  />
                </ElSelect>
              </div>
              <div class="fd-form-item">
                <label>厂号</label>
                <ElSelect
                  v-model="store.spotFactoryCode"
                  placeholder="请先选产地"
                  size="small"
                  filterable
                  clearable
                  :disabled="!store.spotOrigin"
                  @change="onSpotFactoryCodeChange"
                >
                  <ElOption v-for="fc in spotFactoryCodes" :key="fc" :label="fc" :value="fc" />
                </ElSelect>
              </div>
              <div class="fd-form-item">
                <label>部位 / 品名</label>
                <ElSelect
                  v-model="store.spotPart"
                  placeholder="请先选厂号"
                  size="small"
                  filterable
                  clearable
                  :disabled="!store.spotFactoryCode"
                >
                  <ElOption
                    v-for="g in spotPartGroups"
                    :key="g.standard"
                    :label="g.standard"
                    :value="g.standard"
                  />
                </ElSelect>
              </div>
              <div class="fd-form-item">
                <label>取价百分位</label>
                <ElSelect v-model="store.spotPercentile" size="small">
                  <ElOption
                    v-for="opt in PERCENTILE_OPTIONS"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </ElSelect>
              </div>
            </div>
          </ElCollapseItem>

          <!-- 基础参数 -->
          <ElCollapseItem name="basic" title="基础参数">
            <div class="fd-form-grid">
              <div class="fd-form-item">
                <label>关税税率 (%)</label>
                <ElInputNumber
                  v-model="store.tariffRate"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>增值税税率 (%)</label>
                <ElInputNumber
                  v-model="store.vatRate"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>年化资金成本率 (%)</label>
                <ElInputNumber
                  v-model="store.annualFundingCostRate"
                  :min="0"
                  :max="50"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>各项费用（元/吨）</label>
                <ElInputNumber
                  v-model="store.miscFees"
                  :min="0"
                  :max="99999"
                  :precision="1"
                  size="small"
                />
              </div>
            </div>
          </ElCollapseItem>

          <!-- 付款节点参数 -->
          <ElCollapseItem name="payment" title="付款节点参数">
            <div class="fd-form-grid">
              <div class="fd-form-item">
                <label>第一次付款比例 (%)</label>
                <ElInputNumber
                  v-model="store.firstPaymentRatio"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>第一次占用天数 (天)</label>
                <ElInputNumber v-model="store.firstPaymentDays" :min="1" :max="365" size="small" />
              </div>
              <div class="fd-form-item">
                <label>第二次付款比例 (%)</label>
                <ElInputNumber
                  v-model="store.secondPaymentRatio"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>第二次占用天数 (天)</label>
                <ElInputNumber v-model="store.secondPaymentDays" :min="1" :max="365" size="small" />
              </div>
              <div class="fd-form-item">
                <label>尾款付款比例 (%)</label>
                <ElInputNumber
                  v-model="store.finalPaymentRatio"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                />
              </div>
              <div class="fd-form-item">
                <label>尾款占用天数 (天)</label>
                <ElInputNumber v-model="store.finalPaymentDays" :min="1" :max="365" size="small" />
              </div>
            </div>
            <div class="fd-ratio-sum" :class="{ 'is-error': !store.isPaymentRatioValid }">
              付款比例总和: {{ store.paymentRatioSum.toFixed(2) }}%
              <span v-if="!store.isPaymentRatioValid" class="fd-error-tip"> (必须等于100%) </span>
            </div>
          </ElCollapseItem>

          <!-- 时间范围 -->
          <ElCollapseItem name="time" title="时间范围">
            <ElRadioGroup v-model="store.timeRange" class="fd-time-group">
              <ElRadio v-for="opt in TIME_RANGE_OPTIONS" :key="opt.value" :value="opt.value">
                {{ opt.label }}
              </ElRadio>
            </ElRadioGroup>
            <div v-if="store.timeRange === -1" class="fd-time-custom">
              <ElDatePicker
                v-model="store.customStartDate"
                type="date"
                placeholder="开始日期"
                size="small"
                value-format="YYYY-MM-DD"
              />
              <ElDatePicker
                v-model="store.customEndDate"
                type="date"
                placeholder="结束日期"
                size="small"
                value-format="YYYY-MM-DD"
              />
            </div>
          </ElCollapseItem>
        </ElCollapse>
      </div>

      <div class="fd-settings-footer">
        <ElButton @click="handleReset">恢复默认值</ElButton>
        <ElButton @click="handleClose">取消</ElButton>
        <ElButton type="primary" :loading="store.loading" @click="handleCalculate"> 计算 </ElButton>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'
  import { useFuturesDiscountStore } from '@/store/modules/futures-discount/main'
  import { useFuturesDiscount } from '../composables/useFuturesDiscount'
  import { TIME_RANGE_OPTIONS, PERCENTILE_OPTIONS } from '../composables/useFuturesDiscountState'
  import {
    getOrigins,
    getParts,
    getDataSources,
    getFactoryCodes
  } from '@/api/market/futures-discount'
  import { normalizePartName } from '../../composables/usePartNameMap'
  import { ElMessage } from '@/utils/element'

  defineOptions({ name: 'FuturesDiscountSettingsPanel' })

  const props = defineProps<{ visible: boolean }>()
  const emit = defineEmits<{ 'update:visible': [value: boolean] }>()

  const store = useFuturesDiscountStore()
  const { handleCalculate } = useFuturesDiscount()

  const localVisible = computed({
    get: () => props.visible,
    set: (val: boolean) => emit('update:visible', val)
  })

  const activeCollapse = ref(['futures', 'spot', 'basic', 'payment'])

  // ── 产地/部位 动态加载 ──

  const futuresDataSources = ref<string[]>([])
  const spotDataSources = ref<string[]>([])
  const futuresOrigins = ref<string[]>([])
  const futuresParts = ref<string[]>([])
  const futuresFactoryCodes = ref<string[]>([])
  const spotOrigins = ref<string[]>([])
  const spotParts = ref<string[]>([])
  const spotFactoryCodes = ref<string[]>([])

  // 现货产地是否启用：当 store.spotDataSources 全量未指定时，所有产地可用；
  // 当 dataSources 有值时，限定只在 spotOrigins 已选范围内的产地启用
  function spotOriginEnabled(_origin: string): boolean {
    return true // 数据已在后端按 product_category='牛产品' 过滤
  }

  async function loadFuturesDataSources() {
    const res = await getDataSources('期货')
    futuresDataSources.value = res.data?.dataSources ?? []
  }

  async function loadSpotDataSources() {
    const res = await getDataSources('现货')
    spotDataSources.value = res.data?.dataSources ?? []
  }

  async function loadFuturesOrigins() {
    const ds = store.futuresDataSources.join(',')
    const res = await getOrigins('期货', ds)
    futuresOrigins.value = res.data?.origins ?? []
  }

  async function loadSpotOrigins() {
    const ds = store.spotDataSources.join(',')
    const res = await getOrigins('现货', ds)
    spotOrigins.value = res.data?.origins ?? []
  }

  async function onFuturesDataSourceChange() {
    store.futuresOrigin = ''
    store.futuresPart = ''
    store.spotFactoryCode = ''
    futuresOrigins.value = []
    futuresParts.value = []
    futuresFactoryCodes.value = []
    await loadFuturesOrigins()
  }

  async function onSpotDataSourceChange() {
    store.spotOrigin = ''
    store.spotPart = ''
    store.spotFactoryCode = ''
    spotOrigins.value = []
    spotParts.value = []
    spotFactoryCodes.value = []
    await loadSpotOrigins()
  }

  async function onFuturesOriginChange(origin: string) {
    store.futuresPart = ''
    store.spotFactoryCode = ''
    futuresParts.value = []
    futuresFactoryCodes.value = []
    if (origin) {
      const ds = store.futuresDataSources.join(',')
      const res = await getParts('期货', origin, ds)
      futuresParts.value = res.data?.parts ?? []
    }
  }

  // 期货折现货：部位下拉显示用标准名，value 用原始名（保证后端按原始名匹配）
  interface PartGroupOption {
    standard: string
    rawList: string[]
  }

  function groupPartsByStandard(rawParts: string[]): PartGroupOption[] {
    const map = new Map<string, string[]>()
    for (const raw of rawParts) {
      const std = normalizePartName(raw)
      if (!map.has(std)) map.set(std, [])
      map.get(std)!.push(raw)
    }
    return Array.from(map.entries())
      .map(([standard, rawList]) => ({ standard, rawList }))
      .sort((a, b) => a.standard.localeCompare(b.standard))
  }

  const futuresPartGroups = computed<PartGroupOption[]>(() =>
    groupPartsByStandard(futuresParts.value)
  )
  const spotPartGroups = computed<PartGroupOption[]>(() => groupPartsByStandard(spotParts.value))

  /**
   * 标准名 -> 当前选中的原始品名（同一标准名下若存在多个原始名，
   * 选第一个 raw 作为向后端传值的代表）
   */
  const futuresPartToRaw = computed<Record<string, string>>(() => {
    const map: Record<string, string> = {}
    for (const g of futuresPartGroups.value) {
      map[g.standard] = g.rawList[0]
    }
    return map
  })
  const spotPartToRaw = computed<Record<string, string>>(() => {
    const map: Record<string, string> = {}
    for (const g of spotPartGroups.value) {
      map[g.standard] = g.rawList[0]
    }
    return map
  })

  async function onSpotOriginChange(origin: string) {
    store.spotFactoryCode = ''
    store.spotPart = ''
    spotFactoryCodes.value = []
    spotParts.value = []
    if (origin) {
      const ds = store.spotDataSources.join(',')
      const res = await getFactoryCodes('现货', origin, '', ds)
      spotFactoryCodes.value = res.data?.factoryCodes ?? []
    }
  }

  async function onSpotFactoryCodeChange(factoryCode: string) {
    store.spotPart = ''
    spotParts.value = []
    if (factoryCode && store.spotOrigin) {
      const ds = store.spotDataSources.join(',')
      const res = await getParts('现货', store.spotOrigin, ds)
      spotParts.value = res.data?.parts ?? []
    }
  }

  async function onSpotPartChange(part: string) {
    // 保留此函数以保持向后兼容，但厂号不再由部位触发
  }

  // 恢复已选值时联动加载部位 / 厂号
  async function restoreFuturesParts() {
    if (store.futuresOrigin) {
      const ds = store.futuresDataSources.join(',')
      const res = await getParts('期货', store.futuresOrigin, ds)
      futuresParts.value = res.data?.parts ?? []
    }
  }

  async function restoreSpotParts() {
    if (store.spotOrigin) {
      const ds = store.spotDataSources.join(',')
      const res = await getFactoryCodes('现货', store.spotOrigin, '', ds)
      spotFactoryCodes.value = res.data?.factoryCodes ?? []
    }
    // 恢复厂号后再恢复部位
    if (store.spotFactoryCode) {
      const ds = store.spotDataSources.join(',')
      const res = await getParts('现货', store.spotOrigin, ds)
      spotParts.value = res.data?.parts ?? []
    }
  }

  // 打开面板时加载
  watch(localVisible, async (val) => {
    if (val) {
      loadFuturesDataSources()
      loadSpotDataSources()
      loadFuturesOrigins()
      loadSpotOrigins()
      restoreFuturesParts()
      restoreSpotParts()
    }
  })

  function handleReset() {
    store.resetToDefault()
    ElMessage.success('已恢复默认值')
  }

  function handleClose() {
    emit('update:visible', false)
  }
</script>

<style scoped lang="scss">
  .fd-settings-wrapper {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .fd-settings-body {
    flex: 1;
    overflow-y: auto;
  }

  .fd-filter-block {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .fd-select-row {
    display: flex;
    gap: 10px;
  }

  .fd-form-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .fd-form-item {
    display: flex;
    flex-direction: column;
    gap: 4px;

    &.flex-1 {
      flex: 1;
    }

    label {
      font-size: 12px;
      color: #909399;
    }
  }

  .fd-ratio-sum {
    padding: 8px 12px;
    margin-top: 12px;
    font-size: 13px;
    color: var(--art-success);
    background: var(--el-color-success-light-9);
    border-radius: 4px;

    html.dark & {
      background: rgb(34 197 94 / 15%);
    }

    &.is-error {
      color: var(--art-error);
      background: var(--el-color-error-light-9);

      html.dark & {
        background: rgb(239 68 68 / 15%);
      }
    }
  }

  .fd-error-tip {
    font-weight: 600;
  }

  .fd-time-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .fd-time-custom {
    display: flex;
    gap: 8px;
    margin-top: 8px;
  }

  .fd-settings-footer {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    justify-content: flex-end;
    padding: 12px 0;
    background: var(--default-box-color);
    border-top: 1px solid var(--default-border);
  }
</style>
