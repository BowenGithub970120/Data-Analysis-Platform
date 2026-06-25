<template>
  <ElCard class="art-table-card" shadow="never" :class="{ 'dark-filter-theme': isDark }">
    <!------------------------- 筛选区域 ------------------------->
    <div v-if="showFilters" class="filter-section">
      <div class="filter-section__header">
        <span class="filter-section__title">
          <ArtSvgIcon icon="ri:filter-3-line" class="filter-section__icon" />
          筛选条件
        </span>
        <ElTag v-if="activeFilterCount > 0" effect="dark" size="small" type="primary">
          {{ activeFilterCount }} 项已选
        </ElTag>
        <span class="filter-section__mode">
          {{ isMacroMode ? '宏观数据' : '价格数据' }}
        </span>
      </div>
      <ElForm
        :key="isMacroMode ? 'macro-form' : 'price-form'"
        :model="filterForm"
        label-width="88px"
        class="filter-form"
      >
        <ElRow :gutter="20">
          <ElCol v-for="field in filterGroups" :key="field.key" :span="6">
            <ElFormItem :label="field.label">
              <ElSelect
                v-model="filterForm[field.key as keyof typeof filterForm]"
                :placeholder="`请选择${field.label}`"
                multiple
                filterable
                clearable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
              >
                <template #header>
                  <div class="select-header">
                    <ElCheckbox
                      :model-value="field.selectAll.value"
                      :indeterminate="field.indeterminate.value"
                      @change="field.onToggleAll"
                    >
                      全选 ({{
                        (filterForm[field.key as keyof typeof filterForm] as string[]).length
                      }}/{{ field.options.length }})
                    </ElCheckbox>
                  </div>
                </template>
                <ElOption
                  v-for="option in field.options"
                  :key="option"
                  :label="option"
                  :value="option"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="更新时间">
              <ElDatePicker
                :model-value="(filterForm as any).updateDateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始"
                end-placeholder="结束"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 100%"
                @update:model-value="(filterForm as any).updateDateRange = $event"
              />
            </ElFormItem>
          </ElCol>
        </ElRow>
        <div class="filter-actions-bar">
          <div class="filter-tags">
            <ElTag
              v-for="field in filterGroups"
              v-show="(filterForm[field.key as keyof typeof filterForm] as string[]).length > 0"
              :key="`tag-${field.key}`"
              type="info"
              size="small"
              closable
              @close="clearField(field.key as any)"
            >
              {{ field.label }}:
              {{ (filterForm[field.key as keyof typeof filterForm] as string[]).length }} 项
            </ElTag>
            <ElTag
              v-if="(filterForm as any).updateDateRange"
              type="info"
              size="small"
              closable
              @close="(filterForm as any).updateDateRange = null"
            >
              更新时间: {{ (filterForm as any).updateDateRange[0] }} ~
              {{ (filterForm as any).updateDateRange[1] }}
            </ElTag>
          </div>
          <div class="filter-actions">
            <ElButton v-ripple size="small" @click="resetFilters">
              <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />重置
            </ElButton>
            <ElButton v-ripple type="primary" size="small" @click="applyFilters">
              <ArtSvgIcon icon="ri:search-line" class="mr-1" />筛选
            </ElButton>
          </div>
        </div>
      </ElForm>
    </div>

    <!------------------------- 表格头部工具栏 ------------------------->
    <ArtTableHeader v-model:columns="columnConfigs" :loading="loading" @refresh="handleSearch">
      <template #left>
        <ElSpace wrap>
          <!-- 模式切换 -->
          <ElRadioGroup v-model="isMacroMode" @change="handleModeChange">
            <ElRadioButton :value="false">价格数据</ElRadioButton>
            <ElRadioButton :value="true">宏观数据</ElRadioButton>
          </ElRadioGroup>

          <!-- 筛选切换 -->
          <ElButton
            v-ripple
            :type="showFilters ? 'primary' : 'default'"
            @click="showFilters = !showFilters"
          >
            <ArtSvgIcon icon="ri:filter-3-line" class="mr-1" />
            {{ showFilters ? '隐藏筛选' : '高级筛选' }}
          </ElButton>

          <!-- 导出 -->
          <ElButton v-ripple type="warning" @click="handleExport">
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />
            导出
          </ElButton>

          <!-- 批量删除 -->
          <ElButton
            v-if="selectedRows.length > 0"
            v-ripple
            type="danger"
            @click="handleBatchDelete"
          >
            <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
            删除选中 ({{ selectedRows.length }})
          </ElButton>
        </ElSpace>
      </template>
      <template #right>
        <div class="search-container">
          <ElInput
            v-model="searchKeyword"
            placeholder="搜索产品名称、厂号..."
            clearable
            class="search-input"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          >
            <template #prefix><ArtSvgIcon icon="ri:search-line" /></template>
            <template #append><ElButton @click="handleSearch">搜索</ElButton></template>
          </ElInput>
        </div>
      </template>
    </ArtTableHeader>

    <!------------------------- 表格区域 ------------------------->
    <div class="table-container">
      <ArtTable
        :data="isMacroMode ? macroTableData : priceTableData"
        :loading="loading"
        :columns="visibleColumns as any"
        :show-table-header="false"
        table-layout="auto"
        :pagination="pagination"
        @selection-change="handleSelectionChange"
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
        @sort-change="handleSortChange"
      />
    </div>

    <!------------------------- 详情弹窗 ------------------------->
    <ElDialog v-model="detailVisible" title="数据详情" width="640px" destroy-on-close>
      <div v-if="currentRow" class="detail-grid">
        <div v-for="col in detailColumns" :key="col.prop" class="detail-item">
          <span class="label">{{ col.label }}</span>
          <span class="value">{{ getDetailValue(currentRow, col.prop) }}</span>
        </div>
      </div>
      <template #footer>
        <ElButton @click="detailVisible = false">关闭</ElButton>
      </template>
    </ElDialog>
  </ElCard>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { ref, computed } from 'vue'
  import { ElCheckbox } from 'element-plus'
  import { useMooketTab } from '../composables/useMooketTab'
  import type { MooketTableRow, FilterState } from '../composables/useMooketTab.types'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import { useSettingStore } from '@/store/modules/setting'
  import { storeToRefs } from '@/store'

  defineOptions({ name: 'MooketTab' })

  // ==================== 主题 ====================
  const settingStore = useSettingStore()
  const { isDark } = storeToRefs(settingStore)

  // ==================== 筛选面板显示 ====================
  const showFilters = ref(false)

  // ==================== Composable ====================
  const {
    isMacroMode,
    searchKeyword,
    filterForm,
    loading,
    selectedRows,
    columnConfigs,
    visibleColumns,
    filterGroups,
    pagination,
    priceTableData,
    macroTableData,
    currentRow,
    detailVisible,
    handleSearch,
    applyFilters,
    resetFilters,
    handlePageChange,
    handleSizeChange,
    handleSortChange,
    handleSelectionChange,
    handleExport,
    handleBatchDelete,
    handleModeChange,
    clearField,
    formatProductCategory,
    formatPrice,
    formatDate,
    formatNumber,
    formatRatio
  } = useMooketTab()

  // ==================== 详情弹窗列配置 ====================
  // 价格数据字段
  const priceDetailFields = [
    { prop: 'supply_type', label: '供货类型' },
    { prop: 'origin', label: '产地' },
    { prop: 'product_category', label: '产品分类' },
    { prop: 'product_name', label: '部位' },
    { prop: 'spot_price', label: '价格（元/吨）' },
    { prop: 'currency_type', label: '货币类型' },
    { prop: 'price_type', label: '类型' },
    { prop: 'date', label: '日期' },
    { prop: 'factory_code', label: '厂号' },
    { prop: 'feeding_mode', label: '饲养方式' },
    { prop: 'change_value', label: '涨跌值' },
    { prop: 'change_ratio', label: '涨跌幅' }
  ]

  // 宏观数据字段
  const macroDetailFields = [
    { prop: 'supply_type', label: '供货类型' },
    { prop: 'origin', label: '产地' },
    { prop: 'product_category', label: '产品分类' },
    { prop: 'factor_name', label: '指标名称' },
    { prop: 'metric_value', label: '数值' },
    { prop: 'unit', label: '单位' },
    { prop: 'price_type', label: '类型' },
    { prop: 'date', label: '日期' },
    { prop: 'category_path', label: '分类路径' },
    { prop: 'change_value', label: '涨跌值' },
    { prop: 'change_ratio', label: '涨跌幅' }
  ]

  // 根据模式选择详情字段
  const detailColumns = computed(() => (isMacroMode.value ? macroDetailFields : priceDetailFields))

  // Active filter count for header badge
  const activeFilterCount = computed(() => {
    let count = 0
    for (const group of filterGroups.value) {
      const val = filterForm.value[group.key as keyof typeof filterForm.value]
      if (Array.isArray(val) && val.length > 0) count++
    }
    if ((filterForm.value as any).updateDateRange) count++
    return count
  })

  const getDetailValue = (row: MooketTableRow, prop: string): string => {
    switch (prop) {
      case 'product_category':
        return formatProductCategory(row.product_category)
      case 'spot_price':
        return formatPrice(row.spot_price)
      case 'metric_value':
        return formatPrice(row.metric_value)
      case 'date':
        return formatDate(row.date)
      case 'change_value':
        return formatNumber(row.change_value)
      case 'change_ratio':
        return formatRatio(row.change_ratio)
      default: {
        const v = row[prop as keyof MooketTableRow]
        return v === null || v === undefined || v === '' ? '-' : String(v)
      }
    }
  }
</script>

<style lang="scss" scoped>
  .art-table-card {
    display: flex;
    flex-direction: column;
    height: 100%;

    :deep(.el-card__body) {
      display: flex;
      flex: 1;
      flex-direction: column;
      min-height: 0;
      overflow: hidden;
    }
  }

  .filter-section {
    margin-bottom: 20px;
    overflow: hidden;
    background: linear-gradient(135deg, #f5f7fa 0%, #e8eef5 100%);
    border: 1px solid #e4e7ed;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgb(0 0 0 / 6%);
  }

  .filter-section__header {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 14px 24px;
    background: linear-gradient(135deg, rgb(64 158 255 / 6%) 0%, rgb(64 158 255 / 2%) 100%);
    border-bottom: 1px solid rgb(64 158 255 / 10%);
  }

  .filter-section__title {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    font-size: 14px;
    font-weight: 600;
    color: #303133;
    letter-spacing: 0.02em;
  }

  .filter-section__icon {
    font-size: 16px;
    color: var(--el-color-primary);
  }

  .filter-section__mode {
    margin-left: auto;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .filter-form {
    padding: 20px 24px 16px;

    :deep(.el-form-item) {
      margin-bottom: 18px;
    }

    :deep(.el-form-item__label) {
      font-weight: 500;
      color: #303133;
    }

    :deep(.el-select) {
      width: 100%;

      .el-select__wrapper {
        border: 1px solid #dcdfe6;
        border-radius: 6px;
        box-shadow: 0 1px 4px rgb(0 0 0 / 4%);
        transition: all 0.25s ease;

        &:hover {
          border-color: #a0cfff;
          box-shadow: 0 2px 8px rgb(64 158 255 / 8%);
        }

        &.is-focused {
          border-color: #409eff;
          box-shadow: 0 0 0 3px rgb(64 158 255 / 10%);
        }
      }
    }

    :deep(.el-date-editor) {
      width: 100%;
    }
  }

  .filter-actions-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding-top: 4px;
    border-top: 1px dashed rgb(0 0 0 / 6%);
  }

  .filter-tags {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 6px;
  }

  .filter-actions {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
  }

  .select-header {
    padding: 12px 16px;
    background: linear-gradient(135deg, #f5f7fa 0%, #ecf5ff 100%);
    border-bottom: 2px solid #e4e7ed;
  }

  .search-container {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .search-input {
    min-width: 280px;
  }

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;

    :deep(.art-table) {
      height: 100%;
    }
  }

  .detail-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px 18px;
  }

  .detail-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 14px;
    background: rgb(148 163 184 / 8%);
    border: 1px solid rgb(148 163 184 / 15%);
    border-radius: 10px;

    .label {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }

    .value {
      font-size: 14px;
      color: var(--el-text-color-primary);
      word-break: break-all;
    }
  }

  .dark-filter-theme {
    .filter-section {
      background: linear-gradient(135deg, #1f2937 0%, #111827 100%);
      border-color: var(--default-border);
      box-shadow: 0 2px 16px rgb(0 0 0 / 35%);
    }

    .filter-section__header {
      background: linear-gradient(135deg, rgb(96 165 250 / 8%) 0%, rgb(96 165 250 / 2%) 100%);
      border-bottom-color: rgb(148 163 184 / 12%);
    }

    .filter-section__title {
      color: #e5e7eb;
    }

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
    }

    .select-header {
      background: linear-gradient(135deg, rgb(31 41 55 / 96%) 0%, rgb(17 24 39 / 96%) 100%);
      border-color: rgb(148 163 184 / 18%);
    }

    .filter-form {
      :deep(.el-form-item__label) {
        color: #e5e7eb;
      }
    }
  }
</style>
