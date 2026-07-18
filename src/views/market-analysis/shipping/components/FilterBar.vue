<!--
  FilterBar — 海运运价筛选栏

  包含数据源下拉选择、航线多选（按始发地分组）、时间范围快捷选择、查询按钮。
  使用 Element Plus 组件，遵循项目 UI 规范。
-->
<template>
  <div class="shipping-filter-bar art-card">
    <div class="filter-bar__row">
      <!-- 数据源筛选 -->
      <div class="filter-bar__item">
        <label class="filter-bar__label">数据源</label>
        <el-select
          :model-value="selectedSource"
          placeholder="全部数据源"
          clearable
          size="default"
          style="width: 160px"
          @update:model-value="handleSourceChange"
        >
          <el-option label="全部" value="" />
          <el-option v-for="src in sources" :key="src" :label="src" :value="src" />
        </el-select>
      </div>

      <!-- 航线多选（按始发地分组） -->
      <div class="filter-bar__item">
        <label class="filter-bar__label">航线</label>
        <el-select
          :model-value="selectedRouteIds"
          placeholder="全部航线"
          multiple
          clearable
          collapse-tags
          collapse-tags-tooltip
          size="default"
          style="width: 280px"
          @update:model-value="handleRoutesChange"
        >
          <el-option-group
            v-for="(regionRoutes, region) in routesByRegion"
            :key="region"
            :label="REGION_LABELS[region] || region"
          >
            <el-option
              v-for="route in regionRoutes"
              :key="route.id"
              :label="`${route.routeCode} — ${route.routeName}`"
              :value="route.id"
            />
          </el-option-group>
        </el-select>
      </div>

      <!-- 时间范围快捷选择 -->
      <div class="filter-bar__item">
        <label class="filter-bar__label">时间范围</label>
        <el-radio-group
          :model-value="timeRange"
          size="default"
          @update:model-value="handleTimeRangeChange"
        >
          <el-radio-button value="1m">近1月</el-radio-button>
          <el-radio-button value="3m">近3月</el-radio-button>
          <el-radio-button value="6m">近6月</el-radio-button>
          <el-radio-button value="all">全部</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 查询按钮 -->
      <div class="filter-bar__item filter-bar__item--action">
        <el-button type="primary" size="default" @click="handleSearch"> 查询 </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * FilterBar — 海运运价筛选栏
   *
   * 提供数据源、航线（按始发地分组）、时间范围的筛选，触发查询事件由父组件处理。
   */
  import { ref } from 'vue'
  import type { ShippingRoute } from '@/types/shipping'

  defineOptions({ name: 'ShippingFilterBar' })

  /** 始发地中文标签映射 */
  const REGION_LABELS: Record<string, string> = {
    East_Asia: '东亚（中国出口）',
    North_America_West: '北美西岸',
    North_America_East: '北美东岸',
    South_America_East: '南美东岸',
    Oceania: '大洋洲',
    Global: '全球指数'
  }

  const props = defineProps<{
    /** 可用数据源列表 */
    sources: string[]
    /** 当前选中的数据源 */
    selectedSource: string
    /** 当前选中的航线 ID 列表 */
    selectedRouteIds: number[]
    /** 航线列表（用于多选下拉） */
    routes: ShippingRoute[]
    /** 按始发地分组的航线 */
    routesByRegion: Record<string, ShippingRoute[]>
  }>()

  const emit = defineEmits<{
    (e: 'update:selectedSource', value: string): void
    (e: 'update:selectedRouteIds', value: number[]): void
    (e: 'search'): void
  }>()

  /** 时间范围快捷选择 */
  const timeRange = ref<string>('all')

  /** 数据源变更 */
  function handleSourceChange(value: string): void {
    emit('update:selectedSource', value || '')
  }

  /** 航线多选变更 */
  function handleRoutesChange(value: number[]): void {
    emit('update:selectedRouteIds', value)
  }

  /** 时间范围变更：计算 dateStart/dateEnd 并通过 search 事件传递 */
  function handleTimeRangeChange(value: string | number | boolean | undefined): void {
    timeRange.value = String(value || 'all')
    // 时间范围变更后自动触发查询
    handleSearch()
  }

  /** 触发查询 */
  function handleSearch(): void {
    emit('search')
  }
</script>

<style scoped lang="scss">
  .shipping-filter-bar {
    padding: 12px 16px;
  }

  .filter-bar__row {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
  }

  .filter-bar__item {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .filter-bar__label {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary, #606266);
    white-space: nowrap;
  }

  .filter-bar__item--action {
    margin-left: auto;
  }

  @media (width <= 768px) {
    .filter-bar__row {
      flex-direction: column;
      align-items: stretch;
    }

    .filter-bar__item {
      flex-direction: column;
      align-items: stretch;
    }

    .filter-bar__item--action {
      align-items: flex-end;
      margin-left: 0;
    }
  }
</style>
