<template>
  <div class="article-list art-full-height animate-slide-up">
    <!-- 页面标题 -->
    <div class="mb-6 flex items-center justify-between">
      <div>
        <h1 class="text-2xl font-semibold text-text-primary">文章列表</h1>
        <p class="text-sm text-text-muted mt-1">共收录 {{ store.total }} 篇文章</p>
      </div>
      <div class="flex items-center gap-2">
        <!-- 批量删除（有选中时显示） -->
        <button
          v-if="selectedIds.length > 0"
          v-auth="'market-analysis:beef-articles:delete'"
          class="flex items-center gap-2 px-4 py-2 rounded-lg bg-danger/15 text-danger text-sm font-medium hover:bg-danger/25 transition-all duration-200 cursor-pointer border border-danger/30"
          :disabled="batchDeleting"
          @click="handleBatchDelete"
        >
          <span
            v-if="batchDeleting"
            class="w-3.5 h-3.5 border-2 border-danger/40 border-t-danger rounded-full animate-spin"
          ></span>
          <Delete v-else :size="14" class="w-3.5 h-3.5" />
          删除选中（{{ selectedIds.length }}）
        </button>
        <!-- 爬取控制已移至数据概览页面 -->
      </div>
    </div>

    <!-- 搜索和筛选栏 -->
    <div class="glass-card p-4 mb-4">
      <div class="flex flex-wrap gap-3 items-center">
        <!-- 关键词搜索 -->
        <div class="relative flex-1 min-w-[200px]">
          <Search
            class="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted w-3.5 h-3.5"
            :size="14"
          />
          <input
            v-model="store.filters.keyword"
            placeholder="搜索标题或摘要..."
            class="w-full pl-8 pr-4 py-2 rounded-lg bg-bg-panel border border-white/8 text-text-primary text-sm placeholder-text-muted outline-none focus:border-primary/50 transition-colors"
            @keydown.enter="handleSearch"
          />
        </div>

        <!-- 来源筛选 -->
        <el-select
          v-model="articleColumnFilter.source"
          placeholder="全部来源"
          clearable
          filterable
          size="default"
          style="width: 140px"
          @change="handleColumnFilter"
        >
          <el-option v-for="src in columnFilters.source" :key="src" :label="src" :value="src" />
        </el-select>

        <!-- 分类筛选 -->
        <el-select
          v-model="articleColumnFilter.category"
          placeholder="全部分类"
          clearable
          size="default"
          style="width: 120px"
          @change="handleColumnFilter"
        >
          <el-option v-for="cat in columnFilters.category" :key="cat" :label="cat" :value="cat" />
        </el-select>

        <!-- 产品筛选 -->
        <el-select
          v-model="articleColumnFilter.product_type"
          placeholder="全部产品"
          clearable
          size="default"
          style="width: 110px"
          @change="handleColumnFilter"
        >
          <el-option
            v-for="product in columnFilters.product_type"
            :key="product"
            :label="product"
            :value="product"
          />
        </el-select>

        <!-- 排序方式 -->
        <el-select
          v-model="store.filters.sort_by"
          size="default"
          style="width: 130px"
          @change="handleSearch"
        >
          <el-option label="按发布时间" value="publish_time" />
          <el-option label="按爬取时间" value="crawl_time" />
          <el-option label="按来源" value="source" />
        </el-select>

        <!-- 升降序 -->
        <button
          class="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-bg-panel border border-white/8 text-text-secondary text-xs hover:text-text-primary hover:border-primary/40 transition-all cursor-pointer"
          @click="toggleOrder"
        >
          <Sort :size="13" class="w-[13px] h-[13px]" />
          {{ store.filters.order === 'desc' ? '降序' : '升序' }}
        </button>
      </div>

      <!-- 第二行：发布时间范围 -->
      <div class="flex flex-wrap gap-3 items-center mt-3">
        <span class="text-text-muted text-xs whitespace-nowrap flex items-center gap-1">
          <Calendar :size="13" class="w-[13px] h-[13px]" />
          发布时间
        </span>
        <input
          v-model="store.filters.date_from"
          type="date"
          class="px-3 py-1.5 rounded-lg bg-bg-panel border border-white/8 text-text-primary text-sm outline-none focus:border-primary/50 transition-colors cursor-pointer"
          @change="handleSearch"
        />
        <span class="text-text-muted text-xs">至</span>
        <input
          v-model="store.filters.date_to"
          type="date"
          class="px-3 py-1.5 rounded-lg bg-bg-panel border border-white/8 text-text-primary text-sm outline-none focus:border-primary/50 transition-colors cursor-pointer"
          @change="handleSearch"
        />
        <!-- 快捷时间按钮 -->
        <button
          v-for="preset in datePresets"
          :key="preset.label"
          class="px-2.5 py-1 rounded text-xs border transition-all cursor-pointer"
          :class="
            activeDatePreset === preset.label
              ? 'bg-primary/20 text-primary border-primary/40'
              : 'bg-bg-panel text-text-muted border-white/8 hover:text-text-primary hover:border-white/20'
          "
          @click="applyDatePreset(preset)"
        >
          {{ preset.label }}
        </button>

        <!-- 搜索按钮 -->
        <button
          class="px-4 py-2 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 transition-all cursor-pointer"
          @click="handleSearch"
        >
          搜索
        </button>

        <!-- 重置 -->
        <button
          class="px-3 py-2 rounded-lg bg-bg-panel border border-white/8 text-text-secondary text-sm hover:text-text-primary transition-all cursor-pointer"
          @click="handleReset"
        >
          重置
        </button>
      </div>
    </div>

    <!-- 文章表格 -->
    <div class="glass-card overflow-auto flex-1 min-h-0 flex flex-col">
      <el-table
        v-loading="store.loading"
        :data="filteredList"
        element-loading-background="rgba(20,20,20,0.8)"
        element-loading-text="加载中..."
        style="width: 100%; background: transparent"
        :header-cell-style="headerStyle"
        :cell-style="cellStyle"
        row-class-name="table-row"
        @sort-change="handleSortChange"
        @selection-change="handleSelectionChange"
      >
        <!-- 多选 -->
        <el-table-column type="selection" width="46" align="center" />

        <!-- 序号 -->
        <el-table-column type="index" :index="indexMethod" label="序号" width="56" align="center" />

        <!-- 标题 -->
        <el-table-column label="文章标题" min-width="320" show-overflow-tooltip>
          <template #default="{ row }">
            <!-- 所有文章都直接跳转原文链接 -->
            <a
              :href="row.url"
              target="_blank"
              rel="noopener noreferrer"
              class="text-text-primary hover:text-primary transition-colors text-sm leading-snug line-clamp-2 cursor-pointer no-underline"
              :title="row.title"
            >
              <span
                v-if="isPdfUrl(row.url)"
                class="inline-block mr-1 px-1 py-0.5 text-[10px] rounded bg-red-500/15 text-red-400 border border-red-500/20 align-middle"
                >PDF</span
              >{{ row.title }}
            </a>
          </template>
        </el-table-column>

        <!-- 来源 -->
        <el-table-column label="来源" width="160" align="center">
          <template #default="{ row }">
            <span
              v-if="row.source"
              class="inline-block px-2 py-0.5 rounded-full text-xs font-medium border"
              :class="getSourceBadgeClass(row.source)"
            >
              {{ row.source }}
            </span>
            <span v-else class="text-text-muted text-xs">—</span>
          </template>
        </el-table-column>

        <!-- 产品 -->
        <el-table-column label="产品" width="72" align="center">
          <template #default="{ row }">
            <span
              v-if="row.product_type"
              class="inline-block px-2 py-0.5 rounded-full text-xs font-medium border"
              :class="getProductBadgeClass(row.product_type)"
            >
              {{
                row.product_type === '牛产品'
                  ? '牛'
                  : row.product_type === '猪产品'
                    ? '猪'
                    : row.product_type
              }}
            </span>
            <span v-else class="text-text-muted text-xs">—</span>
          </template>
        </el-table-column>

        <!-- 分类 -->
        <el-table-column label="分类" width="90" align="center">
          <template #default="{ row }">
            <span
              v-if="row.category"
              class="inline-block px-2 py-0.5 rounded-full text-xs font-medium border"
              :class="getCategoryBadgeClass(row.category)"
            >
              {{ row.category }}
            </span>
            <span v-else class="text-text-muted text-xs">—</span>
          </template>
        </el-table-column>

        <!-- 发布时间 -->
        <el-table-column label="发布时间" width="150" align="center">
          <template #default="{ row }">
            <span class="text-text-secondary text-xs">{{ row.publish_time || '—' }}</span>
          </template>
        </el-table-column>

        <!-- 爬取时间 -->
        <el-table-column label="爬取时间" width="150" align="center">
          <template #default="{ row }">
            <span class="text-text-muted text-xs">{{ formatTime(row.crawl_time) }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="flex items-center justify-between px-5 py-4 border-t border-white/5">
        <span class="text-xs text-text-muted">共 {{ store.total }} 条记录</span>
        <el-pagination
          v-model:current-page="store.filters.page"
          v-model:page-size="store.filters.page_size"
          :page-sizes="[10, 20, 50, 100]"
          :total="store.total"
          layout="sizes, prev, pager, next, jumper"
          background
          @size-change="handlePageSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, reactive, computed, onMounted } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { Search, Sort, Calendar, Delete } from '@element-plus/icons-vue'
  import { useArticlesStore } from '@/store/modules/beef-articles'
  import api from '@/api/beef/beef-cattle'

  defineOptions({ name: 'MarketBeefArticleList' })

  const store = useArticlesStore()

  // 过滤掉 null/undefined 的文章数据
  const filteredList = computed(() => {
    return store.list.filter((item) => item && typeof item === 'object')
  })

  // 筛选状态
  const activeDatePreset = ref('')

  // 列筛选选项（从全库加载，与当前分页无关）
  const columnFilters = reactive<{ source: string[]; category: string[]; product_type: string[] }>({
    source: [],
    category: [],
    product_type: []
  })

  async function loadFilterOptions() {
    const res = await api.getFilterOptions()
    if (res.code === 200) {
      columnFilters.source = res.data.source
      columnFilters.category = res.data.category
      columnFilters.product_type = res.data.product_type
    }
  }

  // 文章列筛选状态
  const articleColumnFilter = reactive({
    source: '',
    category: '',
    product_type: ''
  })

  // 分页状态
  const currentPage = ref(1)
  const pageSize = ref(20)

  // ── 多选删除 ──
  const selectedIds = ref<number[]>([])
  const batchDeleting = ref(false)

  /** 判断 URL 是否为 PDF */
  function isPdfUrl(url: string): boolean {
    const lowerUrl = url.toLowerCase()
    return lowerUrl.endsWith('.pdf') || lowerUrl.includes('filetype=pdf')
  }

  function handleSelectionChange(rows: Array<{ id?: number }>) {
    selectedIds.value = rows.map((r) => r.id!).filter((id): id is number => id !== undefined)
  }

  async function handleBatchDelete() {
    if (selectedIds.value.length === 0) return

    try {
      await ElMessageBox.confirm(
        `确定删除选中的 ${selectedIds.value.length} 篇文章？此操作不可撤销。`,
        '批量删除',
        {
          confirmButtonText: '确认删除',
          cancelButtonText: '取消',
          type: 'warning',
          center: true,
          distinguishCancelAndClose: true
        }
      )
    } catch (error: unknown) {
      console.error('[index->handleBatchDelete] error:', error)
      return
    }

    const ids = [...selectedIds.value]
    batchDeleting.value = true
    try {
      const result = await api.batchDeleteArticles(ids)
      if (result.code === 200) {
        ElMessage.success(`已删除 ${result.data?.deleted ?? ids.length} 篇`)
        selectedIds.value = []
        await Promise.all([store.fetchArticles(), loadFilterOptions()])
      } else {
        ElMessage.error('批量删除失败')
      }
    } catch (error: unknown) {
      console.error('[index->result] error:', error)
      ElMessage.error('批量删除失败，请稍后重试')
    } finally {
      batchDeleting.value = false
    }
  }

  const headerStyle = () => ({
    background: 'var(--bg-overlay)',
    color: 'var(--text-muted)',
    fontSize: '12px',
    fontWeight: '500',
    borderBottom: '1px solid var(--el-border-color-darker)',
    padding: '12px 0'
  })

  const cellStyle = () => ({
    background: 'transparent',
    borderBottom: '1px solid var(--el-border-color)',
    padding: '14px 0'
  })

  function indexMethod(index: number) {
    return (currentPage.value - 1) * pageSize.value + index + 1
  }

  function getSourceBadgeClass(source: string) {
    const palette: Record<string, string> = {
      USDA外国农业服务局: 'bg-sky-500/15 text-sky-300 border-sky-500/25',
      'Globo Rural（巴西）': 'bg-green-500/15 text-green-300 border-green-500/25',
      MLA澳大利亚肉类与畜牧业: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/25',
      全国畜牧总站: 'bg-orange-500/15 text-orange-300 border-orange-500/25',
      '商务部大宗农产品进口（肉类）': 'bg-red-500/15 text-red-300 border-red-500/25',
      'La Nación（阿根廷）': 'bg-blue-500/15 text-blue-300 border-blue-500/25',
      'Infobae（阿根廷）': 'bg-rose-500/15 text-rose-300 border-rose-500/25',
      'BLS（美国劳工统计局）': 'bg-slate-500/15 text-slate-300 border-slate-500/25',
      领鲜云冻品: 'bg-primary/15 text-primary border-primary/25',
      鸿鹏供应链: 'bg-violet-500/15 text-violet-300 border-violet-500/25',
      Minerva美利华: 'bg-info/15 text-info border-info/25',
      一号牧场资讯: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25',
      和一农业发展集团: 'bg-success/15 text-success border-success/25',
      玉湖百应: 'bg-warning/15 text-warning border-warning/25',
      'Nebraska Public Media（美国）': 'bg-indigo-500/15 text-indigo-300 border-indigo-500/25'
    }
    return palette[source] || 'bg-white/5 text-text-secondary border-white/10'
  }

  function getProductBadgeClass(productType: string) {
    const palette: Record<string, string> = {
      牛产品: 'bg-warning/15 text-warning border-warning/25',
      猪产品: 'bg-danger/15 text-danger border-danger/25'
    }
    return palette[productType] || 'bg-white/5 text-text-secondary border-white/10'
  }

  function getCategoryBadgeClass(category: string) {
    const palette: Record<string, string> = {
      新闻: 'bg-info/15 text-info border-info/25',
      报告: 'bg-warning/15 text-warning border-warning/25',
      研究报告: 'bg-warning/15 text-warning border-warning/25',
      数据报告: 'bg-amber-500/15 text-amber-300 border-amber-500/25',
      微信公众号: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25',
      行业资讯: 'bg-primary/15 text-primary border-primary/25',
      市场动态: 'bg-rose-500/15 text-rose-300 border-rose-500/25'
    }
    return palette[category] || 'bg-white/5 text-text-secondary border-white/10'
  }

  function formatTime(t: string) {
    if (!t) return '—'
    return t.slice(0, 16)
  }

  const datePresets = [
    { label: '今天', days: 0 },
    { label: '近7天', days: 7 },
    { label: '近30天', days: 30 },
    { label: '近90天', days: 90 }
  ]

  function applyDatePreset(preset: { label: string; days: number }) {
    if (activeDatePreset.value === preset.label) {
      activeDatePreset.value = ''
      store.filters.date_from = ''
      store.filters.date_to = ''
    } else {
      activeDatePreset.value = preset.label
      const now = new Date()
      const end = now.toISOString().slice(0, 10)
      const start = new Date(now.getTime() - preset.days * 86400000).toISOString().slice(0, 10)
      store.filters.date_from = start
      store.filters.date_to = end
    }
    currentPage.value = 1
  }

  async function handleSearch() {
    activeDatePreset.value = ''
    // 同步列筛选到 store.filters
    store.filters.source = articleColumnFilter.source
    store.filters.category = articleColumnFilter.category
    store.filters.product_type = articleColumnFilter.product_type
    // 同步分页状态
    store.filters.page = currentPage.value
    store.filters.page_size = pageSize.value
    await store.fetchArticles()
  }

  async function handleColumnFilter() {
    currentPage.value = 1
    // 同步列筛选到 store.filters
    store.filters.source = articleColumnFilter.source
    store.filters.category = articleColumnFilter.category
    store.filters.product_type = articleColumnFilter.product_type
    // 同步分页状态
    store.filters.page = currentPage.value
    store.filters.page_size = pageSize.value
    await store.fetchArticles()
  }

  async function handleReset() {
    activeDatePreset.value = ''
    articleColumnFilter.source = ''
    articleColumnFilter.category = ''
    articleColumnFilter.product_type = ''
    store.filters.keyword = ''
    store.filters.date_from = ''
    store.filters.date_to = ''
    store.filters.source = ''
    store.filters.category = ''
    store.filters.product_type = ''
    currentPage.value = 1
    store.filters.page = currentPage.value
    store.filters.page_size = pageSize.value
    await store.fetchArticles()
  }

  function toggleOrder() {
    store.filters.order = store.filters.order === 'desc' ? 'asc' : 'desc'
    store.fetchArticles()
  }

  function handleSortChange({ prop, order }: { prop?: string | null; order?: string | null }) {
    if (prop) store.filters.sort_by = prop
    store.filters.order = order === 'ascending' ? 'asc' : 'desc'
    store.fetchArticles()
  }

  function handlePageChange(page: number) {
    currentPage.value = page
    store.filters.page = page
    store.fetchArticles()
  }

  function handlePageSizeChange(size: number) {
    pageSize.value = size
    currentPage.value = 1
    store.filters.page = 1
    store.filters.page_size = size
    store.fetchArticles()
  }

  onMounted(async () => {
    // 同步初始状态
    store.filters.source = articleColumnFilter.source
    store.filters.category = articleColumnFilter.category
    store.filters.product_type = articleColumnFilter.product_type
    store.filters.page = currentPage.value
    store.filters.page_size = pageSize.value
    // 并行加载：文章列表 + 全库筛选选项 + 来源列表
    await Promise.all([store.fetchArticles(), loadFilterOptions()])
  })
</script>

<style scoped>
  ::deep(.table-row:hover td) {
    background-color: rgb(64 128 255 / 4%) !important;
  }

  ::deep(.el-loading-mask) {
    border-radius: 12px;
  }

  input[type='date'] {
    color-scheme: light dark;
  }

  input[type='date']::-webkit-calendar-picker-indicator {
    cursor: pointer;
    filter: invert(0.6);
  }
</style>
