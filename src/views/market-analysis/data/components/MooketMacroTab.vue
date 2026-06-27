<template>
  <ElCard class="art-table-card" shadow="never">
    <!-- 筛选区 -->
    <div class="filter-section">
      <ElForm :model="filterForm" label-width="88px" class="filter-form">
        <ElRow :gutter="20">
          <ElCol :span="6">
            <ElFormItem label="因子名称">
              <ElSelect
                v-model="filterForm.factorName"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.factor_name || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="分类路径">
              <ElSelect
                v-model="filterForm.categoryPath"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.category_path || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="日期范围">
              <ElDatePicker
                v-model="filterForm.dateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始日期"
                end-placeholder="结束日期"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="搜索">
              <ElInput
                v-model="filterForm.keyword"
                placeholder="搜索因子名称/分类"
                clearable
                @keyup.enter="loadData"
              >
                <template #append>
                  <ElButton @click="loadData">
                    <ArtSvgIcon icon="ri:search-line" />
                  </ElButton>
                </template>
              </ElInput>
            </ElFormItem>
          </ElCol>
        </ElRow>
        <div class="filter-actions">
          <ElButton type="primary" @click="loadData">查询</ElButton>
          <ElButton @click="resetFilters">重置</ElButton>
          <ElButton type="success" @click="handleSync">同步数据</ElButton>
          <ElButton type="danger" :disabled="!selectedIds.length" @click="onBatchDelete">
            批量删除
          </ElButton>
          <ElButton type="danger" plain @click="handleClearAll">清空全部</ElButton>
        </div>
      </ElForm>
    </div>

    <!-- 数据表格 -->
    <ElTable
      v-loading="loading"
      :data="data"
      style="width: 100%"
      height="calc(100vh - 320px)"
      @sort-change="handleSortChange"
      @selection-change="handleSelectionChange"
    >
      <ElTableColumn type="selection" width="55" />
      <ElTableColumn prop="date" label="日期" width="120" sortable="custom" />
      <ElTableColumn prop="factor_name" label="因子名称" min-width="180" show-overflow-tooltip />
      <ElTableColumn prop="metric_value" label="数值" width="120" align="right">
        <template #default="{ row }">
          {{ row.metric_value !== null ? row.metric_value : '-' }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="unit" label="单位" width="100" />
      <ElTableColumn prop="category_path" label="分类路径" min-width="200" show-overflow-tooltip />
      <ElTableColumn prop="frequency" label="频率" width="100" />
      <ElTableColumn prop="source" label="来源" width="120" />
      <ElTableColumn label="操作" width="100" fixed="right" align="center">
        <template #default="{ row }">
          <ElButton type="danger" link size="small" @click="handleDelete(row.id)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <!-- 分页 -->
    <div class="pagination-container">
      <ElPagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[20, 50, 100, 200]"
        :total="total"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="loadData"
        @current-change="loadData"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { useMooketMacroTab } from '../composables/useMooketMacroTab'

  const {
    loading,
    data,
    total,
    filterForm,
    pagination,
    distinctOptions,
    loadData,
    handleSortChange,
    handleDelete,
    handleBatchDelete,
    handleClearAll,
    handleSync,
    resetFilters
  } = useMooketMacroTab()

  const selectedIds = ref<number[]>([])

  const handleSelectionChange = (selection: any[]) => {
    selectedIds.value = selection.map((item) => item.id)
  }

  const onBatchDelete = () => {
    handleBatchDelete(selectedIds.value)
  }

  onMounted(() => {
    // loadDistinctOptions and loadData are already called in useMooketMacroTab's onMounted
  })
</script>

<style scoped lang="scss">
  .filter-section {
    margin-bottom: 16px;
    padding: 16px;
    background-color: var(--el-fill-color-light);
    border-radius: 8px;
  }
  .filter-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    margin-top: 16px;
  }
  .pagination-container {
    display: flex;
    justify-content: flex-end;
    margin-top: 16px;
  }
</style>
