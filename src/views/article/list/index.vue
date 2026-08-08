<!-- 文章列表页面 -->
<template>
  <div class="article-list-page art-full-height">
    <ElRow :gutter="16" class="mb-4" align="middle">
      <ElCol :xs="24" :lg="14">
        <div class="flex items-center gap-2 flex-wrap">
          <ElButton v-auth="'article:add'" type="primary" @click="toAddArticle">
            <ArtSvgIcon icon="ri:add-line" class="mr-1" />
            新增文章
          </ElButton>
          <ElButton @click="showFilters = !showFilters">
            <ArtSvgIcon icon="ri:filter-3-line" class="mr-1" />
            {{ showFilters ? '隐藏筛选' : '高级筛选' }}
          </ElButton>
          <ElButton
            v-auth="'article:export'"
            type="success"
            :loading="exportingBatch"
            :disabled="selectedArticles.length === 0"
            @click="handleBatchExportPDF"
          >
            <ArtSvgIcon icon="ri:file-zip-line" class="mr-1" />
            批量导出PDF ({{ selectedArticles.length }})
          </ElButton>
        </div>
      </ElCol>

      <ElCol :xs="24" :lg="10">
        <div class="article-toolbar-right">
          <ArtTableHeader
            v-model:columns="tableColumns"
            :loading="isLoading"
            layout="refresh,size,fullscreen,columns,settings"
            @refresh="refreshList"
          />

          <ElInput
            v-model="searchVal"
            :prefix-icon="Search"
            clearable
            placeholder="输入文章标题查询"
            class="article-search-input"
            @keyup.enter="searchArticle"
          >
            <template #append>
              <ElButton @click="searchArticle">
                <ArtSvgIcon icon="ri:search-line" />
              </ElButton>
            </template>
          </ElInput>
        </div>
      </ElCol>
    </ElRow>

    <!-- 高级筛选区域 -->
    <div v-show="showFilters" class="filter-section">
      <ElForm :model="filterForm" label-width="80px" class="filter-form">
        <ElRow :gutter="20">
          <ElCol :xs="24" :sm="12" :lg="6">
            <ElFormItem label="年份">
              <ElSelect
                v-model="filterForm.years"
                placeholder="请选择年份"
                multiple
                clearable
                collapse-tags
                @change="applyFilters"
              >
                <ElOption v-for="year in allYears" :key="year" :label="year" :value="year" />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :lg="6">
            <ElFormItem label="作者">
              <ElSelect
                v-model="filterForm.authors"
                placeholder="请选择作者"
                multiple
                filterable
                clearable
                collapse-tags
                @change="applyFilters"
              >
                <ElOption
                  v-for="author in allAuthors"
                  :key="author"
                  :label="author"
                  :value="author"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :lg="6">
            <ElFormItem label="信息来源">
              <ElSelect
                v-model="filterForm.sources"
                placeholder="请选择信息来源"
                multiple
                filterable
                clearable
                collapse-tags
                @change="applyFilters"
              >
                <ElOption
                  v-for="source in allSources"
                  :key="source"
                  :label="source"
                  :value="source"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="12" :lg="6">
            <ElFormItem label="分类">
              <ElSelect
                v-model="filterForm.categories"
                placeholder="请选择分类"
                multiple
                filterable
                clearable
                collapse-tags
                @change="applyFilters"
              >
                <ElOption
                  v-for="cat in categories"
                  :key="cat.id"
                  :label="cat.name"
                  :value="cat.name"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
        </ElRow>
        <ElRow>
          <ElCol :xs="24" class="filter-actions">
            <div class="filter-summary">
              <ElTag
                v-if="filterForm.years.length > 0"
                type="primary"
                closable
                @close="
                  () => {
                    clearYears()
                    applyFilters()
                  }
                "
              >
                年份: {{ filterForm.years.join(', ') }}
              </ElTag>
              <ElTag
                v-if="filterForm.authors.length > 0"
                type="success"
                closable
                @close="
                  () => {
                    clearAuthors()
                    applyFilters()
                  }
                "
              >
                作者: {{ filterForm.authors.length }} 项
              </ElTag>
              <ElTag
                v-if="filterForm.sources.length > 0"
                type="warning"
                closable
                @close="
                  () => {
                    clearSources()
                    applyFilters()
                  }
                "
              >
                信息来源: {{ filterForm.sources.length }} 项
              </ElTag>
              <ElTag
                v-if="filterForm.categories.length > 0"
                type="info"
                closable
                @close="
                  () => {
                    clearCategories()
                    applyFilters()
                  }
                "
              >
                分类: {{ filterForm.categories.length }} 项
              </ElTag>
            </div>
            <div class="filter-buttons">
              <ElButton @click="onResetFilters">
                <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />
                重置筛选
              </ElButton>
              <ElButton type="primary" @click="applyFilters">
                <ArtSvgIcon icon="ri:search-line" class="mr-1" />
                应用筛选
              </ElButton>
            </div>
          </ElCol>
        </ElRow>
      </ElForm>
    </div>

    <div class="mt-3">
      <ElTable
        v-loading="isLoading"
        :data="articleList"
        :stripe="tableStore.isZebra"
        :border="tableStore.isBorder"
        :size="tableStore.tableSize"
        style="width: 100%"
        class="article-table"
        :header-cell-style="
          tableStore.isHeaderBackground ? { background: 'var(--el-fill-color-light)' } : {}
        "
        @row-click="(row: any, column: any) => handleRowClick(row as Article, column)"
        @selection-change="handleSelectionChange"
      >
        <ElTableColumn
          v-for="col in visibleColumns"
          :key="col.prop || col.type"
          :type="col.type"
          :prop="col.prop"
          :label="col.label"
          :width="col.width"
          :min-width="col.minWidth"
          :align="col.align"
          :fixed="col.fixed"
          :show-overflow-tooltip="col.showOverflowTooltip"
        >
          <template v-if="col.type === 'globalIndex'" #default="{ $index }">
            <span>{{ (currentPage - 1) * pageSize + $index + 1 }}</span>
          </template>
          <template v-else #default="{ row }">
            <!-- 文章名称 -->
            <span v-if="col.prop === 'title'" class="text-primary c-p hover:underline">
              {{ row.title }}
            </span>

            <!-- 创建时间 -->
            <span v-else-if="col.prop === 'createdAt'">
              {{ row.createdAt ? useDateFormat(row.createdAt, 'YYYY-MM-DD HH:mm').value : '-' }}
            </span>

            <!-- 发布时间 -->
            <span v-else-if="col.prop === 'publishTime'">
              {{ row.publishTime ? useDateFormat(row.publishTime, 'YYYY-MM-DD HH:mm').value : '-' }}
            </span>

            <!-- 最后更新 -->
            <span v-else-if="col.prop === 'updatedAt'">
              {{ row.updatedAt ? useDateFormat(row.updatedAt, 'YYYY-MM-DD HH:mm').value : '-' }}
            </span>

            <!-- 阅读数量 -->
            <div v-else-if="col.prop === 'viewCount'" class="flex-c justify-center">
              <ArtSvgIcon icon="ri:eye-line" class="mr-1 text-sm" />
              <span>{{ row.viewCount || 0 }}</span>
            </div>

            <!-- 作者 -->
            <span v-else-if="col.prop === 'author'">
              <span v-if="row.author">{{ row.author }}</span>
              <ElTag v-else type="info" size="small">匿名</ElTag>
            </span>

            <!-- 信息来源 -->
            <template v-else-if="col.prop === 'source'">
              <span
                v-if="row.source"
                class="inline-block px-2 py-0.5 rounded-full text-xs font-medium border"
                :class="getSourceBadgeClass(row.source)"
              >
                {{ row.source }}
              </span>
              <span v-else class="text-g-400">未知</span>
            </template>

            <!-- 分类 -->
            <template v-else-if="col.prop === 'category'">
              <span
                v-if="getCategoryName(row as Article)"
                class="inline-block px-2 py-0.5 rounded-full text-xs font-medium border"
                :class="getCategoryBadgeClass(getCategoryName(row as Article) || '')"
              >
                {{ getCategoryName(row as Article) }}
              </span>
              <span v-else class="text-g-400">未分类</span>
            </template>

            <!-- 状态 -->
            <template v-else-if="col.prop === 'status'">
              <div @click.stop>
                <ElDropdown
                  trigger="click"
                  @command="(cmd) => handleStatusChange(row as Article, cmd)"
                >
                  <span class="c-p flex items-center">
                    <ElTag :type="statusTagType(row.status)" size="small" disable-transitions>{{
                      statusLabel(row.status)
                    }}</ElTag>
                    <ArtSvgIcon icon="ri:arrow-down-s-line" class="ml-0.5 text-xs text-g-400" />
                  </span>
                  <template #dropdown>
                    <ElDropdownMenu>
                      <ElDropdownItem command="published">已发布</ElDropdownItem>
                      <ElDropdownItem command="draft">草稿</ElDropdownItem>
                      <ElDropdownItem command="archived">已归档</ElDropdownItem>
                    </ElDropdownMenu>
                  </template>
                </ElDropdown>
              </div>
            </template>

            <!-- 操作 -->
            <div v-else-if="col.prop === 'actions'" class="flex items-center" @click.stop>
              <ArtButtonTable
                type="edit"
                permission="article:edit"
                @click="toEdit(row as Article)"
              />
              <ArtButtonTable
                type="delete"
                permission="article:delete"
                @click="handleDelete(row as Article)"
              />
            </div>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <div v-if="showEmpty" style="margin-top: 16vh">
      <ElEmpty :description="`未找到相关数据 ${EmojiText[0]}`" />
    </div>

    <div style="display: flex; justify-content: center; margin-top: 20px">
      <ElPagination
        v-model:current-page="currentPage"
        size="default"
        background
        :page-size="pageSize"
        :pager-count="9"
        layout="prev, pager, next, total,jumper"
        :total="total"
        :hide-on-single-page="true"
        @current-change="(val) => handleCurrentChange(val, searchVal, filterForm)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  // 审计#9: 类型错误已修复
  import { Search } from '@element-plus/icons-vue'
  import { useDateFormat } from '@vueuse/core'
  import EmojiText from '@/utils/ui/emojo'
  import { useTableStore } from '@/store/modules/table'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import type { ColumnOption } from '@/types/component'
  import type { Article } from '@/api/beef/article-sqlite'
  import { useArticleList } from './composables/useArticleList'
  import { useArticleFilters } from './composables/useArticleFilters'
  import { useArticleActions } from './composables/useArticleActions'

  defineOptions({ name: 'ArticleList' })

  // ─── Store ────────────────────────────────────────────────
  const tableStore = useTableStore()

  // ─── Composables ─────────────────────────────────────────
  const {
    articleList,
    isLoading,
    currentPage,
    pageSize,
    total,
    categories,
    getCategoryName,
    loadCategories,
    getArticleList,
    handleCurrentChange
  } = useArticleList()

  const {
    showFilters,
    filterForm,
    allYears,
    allAuthors,
    allSources,
    loadFilterOptions,
    resetFilters,
    clearYears,
    clearAuthors,
    clearSources,
    clearCategories,
    getSourceBadgeClass,
    getCategoryBadgeClass
  } = useArticleFilters()

  const {
    exportingBatch,
    selectedArticles,
    preloadPdfDeps,
    statusLabel,
    statusTagType,
    toEdit,
    toAddArticle,
    handleRowClick,
    handleSelectionChange,
    handleStatusChange,
    handleDelete,
    handleBatchExportPDF
  } = useArticleActions(getCategoryName, () => refreshList())

  // ─── 搜索 ─────────────────────────────────────────────────
  const searchVal = ref('')

  const refreshList = async (backTop = false) => {
    await getArticleList(searchVal.value, filterForm.value, { backTop })
  }

  const searchArticle = () => {
    currentPage.value = 1
    refreshList(true)
  }

  const applyFilters = () => {
    currentPage.value = 1
    refreshList(true)
  }

  const onResetFilters = () => {
    resetFilters()
    applyFilters()
  }

  // ─── 计算 ─────────────────────────────────────────────────
  const showEmpty = computed(() => articleList.value.length === 0 && !isLoading.value)

  // ─── 表格列配置 ───────────────────────────────────────────
  const tableColumns = ref<ColumnOption[]>([
    { type: 'selection', width: 55, checked: true, visible: true },
    { type: 'globalIndex', width: 60, label: '序号', checked: true, visible: true },
    {
      prop: 'title',
      label: '文章名称',
      minWidth: 200,
      showOverflowTooltip: true,
      checked: true,
      visible: true
    },
    { prop: 'createdAt', label: '创建时间', width: 160, checked: true, visible: true },
    { prop: 'publishTime', label: '发布时间', width: 160, checked: true, visible: true },
    { prop: 'updatedAt', label: '最后更新', width: 160, checked: true, visible: true },
    {
      prop: 'viewCount',
      label: '阅读数量',
      width: 120,
      align: 'center',
      checked: true,
      visible: true
    },
    {
      prop: 'author',
      label: '作者',
      width: 150,
      showOverflowTooltip: true,
      checked: true,
      visible: true
    },
    {
      prop: 'source',
      label: '信息来源',
      width: 120,
      align: 'center',
      checked: true,
      visible: true
    },
    {
      prop: 'category',
      label: '分类',
      width: 120,
      showOverflowTooltip: true,
      checked: true,
      visible: true
    },
    { prop: 'status', label: '状态', width: 100, align: 'center', checked: true, visible: true },
    { prop: 'actions', label: '操作', width: 180, align: 'center', checked: true, visible: true }
  ])

  const visibleColumns = computed(() =>
    tableColumns.value.filter((col) => col.visible !== false && col.checked !== false)
  )

  // ─── 生命周期 ─────────────────────────────────────────────
  onMounted(async () => {
    preloadPdfDeps()
    await loadCategories()
    loadFilterOptions()
    refreshList()
  })
</script>

<style lang="scss">
  .article-list-page {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .article-toolbar-right {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: flex-end;
  }

  .article-search-input {
    width: 100%;
    max-width: 300px;
  }

  @media only screen and (width <= 1200px) {
    .article-toolbar-right {
      justify-content: flex-start;
    }
  }

  @media only screen and (width <= 768px) {
    .article-search-input {
      max-width: none;
    }
  }

  .article-table {
    :deep(.el-table__row) {
      cursor: pointer;
      transition: all 0.2s;

      &:hover {
        background-color: var(--el-fill-color-light);
      }
    }
  }

  // 表格工具栏样式
  :deep(.art-table-header) {
    margin-bottom: 12px;
  }

  // 筛选区域样式
  .filter-section {
    padding: 24px;
    margin-bottom: 20px;
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color-light);
    border-radius: 12px;

    .filter-form {
      :deep(.el-form-item) {
        margin-bottom: 20px;
      }

      :deep(.el-form-item__label) {
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      :deep(.el-select) {
        width: 100%;
      }

      .filter-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        align-items: center;
        justify-content: space-between;
        padding-top: 16px;
        margin-top: 8px;
        border-top: 1px solid var(--el-border-color-light);

        .filter-summary {
          display: flex;
          flex: 1;
          flex-wrap: wrap;
          gap: 8px;

          .el-tag {
            padding: 6px 12px;
            font-size: 13px;
            font-weight: 500;
            border-radius: 6px;
          }
        }

        .filter-buttons {
          display: flex;
          gap: 12px;

          .el-button {
            padding: 10px 20px;
            font-weight: 600;
            border-radius: 8px;
            transition: all 0.3s;

            &:hover {
              transform: translateY(-2px);
            }
          }
        }
      }
    }
  }
</style>
