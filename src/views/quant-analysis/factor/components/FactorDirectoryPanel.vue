<template>
  <div class="fd-directory-panel glass-card">
    <!-- ── 头部统计 ──────────────────────────────────────── -->
    <div class="fd-header">
      <div class="fd-header__title-row">
        <h3 class="fd-header__title">
          <i class="ri-folder-3-line"></i>
          统一因子目录
        </h3>
        <el-button size="small" :loading="loading" @click="fetchData">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>

      <!-- 统计卡片行 -->
      <div v-if="stats" class="fd-stats-row">
        <div class="fd-stat-card">
          <span class="fd-stat-card__value">{{ stats.total }}</span>
          <span class="fd-stat-card__label">因子总数</span>
        </div>
        <div class="fd-stat-card fd-stat-card--implemented">
          <span class="fd-stat-card__value">{{ stats.implemented }}</span>
          <span class="fd-stat-card__label">已实现</span>
        </div>
        <div
          v-for="(count, source) in stats.by_source"
          :key="source"
          class="fd-stat-card"
          :class="`fd-stat-card--${getSourceColor(source)}`"
        >
          <span class="fd-stat-card__value">{{ count }}</span>
          <span class="fd-stat-card__label">{{ source }}</span>
        </div>
      </div>
    </div>

    <!-- ── 筛选工具栏 ────────────────────────────────────── -->
    <div class="fd-toolbar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索因子名称 / 描述 / 分类"
        clearable
        size="small"
        style="flex: 1; min-width: 200px"
      >
        <template #prefix><i class="ri-search-line"></i></template>
      </el-input>

      <el-select
        v-model="sourceFilter"
        placeholder="全部来源"
        clearable
        size="small"
        style="width: 140px"
      >
        <el-option v-for="s in allSources" :key="s" :label="s" :value="s" />
      </el-select>

      <el-select
        v-model="categoryFilter"
        placeholder="全部分类"
        clearable
        size="small"
        style="width: 140px"
      >
        <el-option v-for="c in allCategories" :key="c" :label="c" :value="c" />
      </el-select>

      <el-select v-model="implFilter" size="small" style="width: 110px">
        <el-option label="全部状态" value="all" />
        <el-option label="已实现" value="implemented" />
        <el-option label="未实现" value="not_implemented" />
      </el-select>

      <span class="fd-toolbar-count">{{ filteredFactors.length }} 个</span>
    </div>

    <!-- ── 因子表格 ──────────────────────────────────────── -->
    <div class="fd-table-wrap">
      <el-table
        :data="pagedFactors"
        stripe
        size="small"
        :default-sort="{ prop: 'value', order: 'ascending' }"
        @sort-change="onSortChange"
      >
        <el-table-column prop="value" label="因子 ID" sortable="custom" min-width="120">
          <template #default="{ row }">
            <code class="fd-factor-id">{{ row.value }}</code>
          </template>
        </el-table-column>

        <el-table-column prop="label" label="名称" sortable="custom" min-width="140" />

        <el-table-column prop="source" label="来源" sortable="custom" width="110">
          <template #default="{ row }">
            <el-tag :type="getSourceTagType(row.source)" size="small" effect="plain">
              {{ row.source }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="category" label="分类" sortable="custom" width="100">
          <template #default="{ row }">
            <span class="fd-category-badge" :class="`fd-cat--${getCategoryColor(row.category)}`">
              {{ row.category }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="code_type" label="类型" width="80">
          <template #default="{ row }">
            <span class="fd-code-type">{{ row.code_type || '-' }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="implemented" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.implemented" type="success" size="small" effect="dark">
              <i class="ri-checkbox-circle-line"></i> 可用
            </el-tag>
            <el-tag v-else type="info" size="small" effect="plain">
              <i class="ri-time-line"></i> 待实现
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />

        <el-table-column label="公式" min-width="200">
          <template #default="{ row }">
            <div v-if="row.formula" class="fd-formula-cell" :title="row.formula">
              <i class="ri-functions"></i>
              <code>{{ row.formula }}</code>
            </div>
            <span v-else class="fd-no-formula">-</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              :disabled="!row.implemented"
              @click="handleOpenInEditor((row as any))"
            >
              <i class="ri-code-s-slash-line"></i> 编辑
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="fd-pagination">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredFactors.length"
          :page-sizes="[20, 50, 100, 200]"
          layout="total, sizes, prev, pager, next"
          size="small"
          @size-change="pageSize = $event"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, watch } from 'vue'
  import { factorApi, type RegistryStats, type RegistryFileItem } from '@/api/quant/factor'
  import { useFactorEditBridge } from '../composables/editor/useFactorEditBridge'
  import { catalogVersion } from '../composables/core/useFactorState'

  // ── 桥接 ──────────────────────────────────────────────────────
  const { requestEdit } = useFactorEditBridge()

  const emit = defineEmits<{
    'open-in-editor': [factor: RegistryFileItem]
  }>()

  // ── State ──────────────────────────────────────────────────────────────
  const loading = ref(false)
  const stats = ref<RegistryStats | null>(null)
  const factors = ref<RegistryFileItem[]>([])

  const searchKeyword = ref('')
  const sourceFilter = ref('')
  const categoryFilter = ref('')
  const implFilter = ref<'all' | 'implemented' | 'not_implemented'>('all')

  const currentPage = ref(1)
  const pageSize = ref(50)

  const sortProp = ref('value')
  const sortOrder = ref<'ascending' | 'descending'>('ascending')

  // ── Computed ───────────────────────────────────────────────────
  const allSources = computed(() => {
    const sources = new Set(factors.value.map((f) => f.source).filter(Boolean))
    return Array.from(sources).sort()
  })

  const allCategories = computed(() => {
    const cats = new Set(factors.value.map((f) => f.category).filter(Boolean))
    return Array.from(cats).sort()
  })

  const filteredFactors = computed(() => {
    let list = [...factors.value]

    if (sourceFilter.value) {
      list = list.filter((f) => f.source === sourceFilter.value)
    }
    if (categoryFilter.value) {
      list = list.filter((f) => f.category === categoryFilter.value)
    }
    if (implFilter.value === 'implemented') {
      list = list.filter((f) => f.implemented)
    } else if (implFilter.value === 'not_implemented') {
      list = list.filter((f) => !f.implemented)
    }

    if (searchKeyword.value.trim()) {
      const kw = searchKeyword.value.trim().toLowerCase()
      list = list.filter(
        (f) =>
          f.value.toLowerCase().includes(kw) ||
          f.label.toLowerCase().includes(kw) ||
          f.description.toLowerCase().includes(kw) ||
          (f.category || '').toLowerCase().includes(kw) ||
          (f.formula || '').toLowerCase().includes(kw)
      )
    }

    // 排序
    const prop = sortProp.value as keyof RegistryFileItem
    const asc = sortOrder.value === 'ascending' ? 1 : -1
    list.sort((a, b) => {
      const va = a[prop] ?? ''
      const vb = b[prop] ?? ''
      if (typeof va === 'boolean' && typeof vb === 'boolean') return (Number(va) - Number(vb)) * asc
      return String(va).localeCompare(String(vb), 'zh') * asc
    })

    return list
  })

  const pagedFactors = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    return filteredFactors.value.slice(start, start + pageSize.value)
  })

  // ── Methods ────────────────────────────────────────────────────
  async function fetchData() {
    loading.value = true
    try {
      const [statsRes, filesRes] = await Promise.all([
        factorApi.getRegistryStats(),
        factorApi.getRegistryFiles()
      ])
      stats.value = statsRes
      factors.value = filesRes.items || []
    } catch (e) {
      console.error('[FactorDirectory] 加载失败:', e)
    } finally {
      loading.value = false
    }
  }

  function onSortChange({ prop, order }: { prop: string | null; order: string | null }) {
    sortProp.value = prop || 'value'
    sortOrder.value = (order as 'ascending' | 'descending') || 'ascending'
  }

  function getSourceTagType(source: string): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
    const map: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
      内置因子: 'primary',
      Alpha101: 'success',
      Alpha191: 'warning',
      自定义因子: 'danger'
    }
    return map[source] || 'info'
  }

  function getSourceColor(source: string): string {
    const map: Record<string, string> = {
      内置因子: 'blue',
      Alpha101: 'green',
      Alpha191: 'orange',
      自定义因子: 'purple'
    }
    return map[source] || 'gray'
  }

  const CATEGORY_COLORS: Record<string, string> = {
    价格动量: 'blue',
    动量类: 'blue',
    趋势: 'green',
    趋势类: 'green',
    量价: 'purple',
    量价类: 'purple',
    波动: 'orange',
    波动类: 'orange',
    风险: 'red',
    日内: 'cyan',
    震荡: 'teal',
    momentum: 'blue',
    volatility: 'orange'
  }

  function getCategoryColor(cat: string): string {
    return CATEGORY_COLORS[cat] || 'gray'
  }

  /** 在 Monaco 编辑器中打开因子 */
  function handleOpenInEditor(row: RegistryFileItem) {
    requestEdit(row)
    emit('open-in-editor', row)
  }

  onMounted(fetchData)

  // 编辑器保存后自动刷新目录（#1 闭环修复）
  watch(catalogVersion, (v) => {
    if (v > 0) fetchData()
  })
</script>

<style scoped lang="scss">
  .fd-directory-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;
    height: 100%;
    padding: 16px;
  }

  // ── Header ──────────────────────────────────────────────────
  .fd-header {
    &__title-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
    }

    &__title {
      display: flex;
      gap: 8px;
      align-items: center;
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      color: var(--art-gray-900, #0f172a);

      i {
        color: var(--el-color-primary);
      }
    }
  }

  // ── Stats Row ───────────────────────────────────────────────
  .fd-stats-row {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }

  .fd-stat-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 80px;
    padding: 8px 16px;
    background: rgb(148 163 184 / 8%);
    border-radius: var(--radius-lg);

    &__value {
      font-size: 20px;
      font-weight: 700;
      line-height: 1.2;
      color: var(--art-gray-800, #1e293b);
    }

    &__label {
      margin-top: 2px;
      font-size: 11px;
      color: var(--art-gray-500, #64748b);
    }

    &--implemented {
      background: rgb(34 197 94 / 10%);

      .fd-stat-card__value {
        color: var(--art-success);
      }
    }

    &--blue {
      background: rgb(59 130 246 / 10%);

      .fd-stat-card__value {
        color: #3b82f6;
      }
    }

    &--green {
      background: rgb(34 197 94 / 10%);

      .fd-stat-card__value {
        color: var(--art-success);
      }
    }

    &--orange {
      background: rgb(249 115 22 / 10%);

      .fd-stat-card__value {
        color: #f97316;
      }
    }

    &--purple {
      background: rgb(168 85 247 / 10%);

      .fd-stat-card__value {
        color: #a855f7;
      }
    }
  }

  // ── Toolbar ─────────────────────────────────────────────────
  .fd-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;

    .fd-toolbar-count {
      margin-left: auto;
      font-size: 12px;
      color: var(--art-gray-500, #64748b);
      white-space: nowrap;
    }
  }

  // ── Table ──────────────────────────────────────────────────
  .fd-table-wrap {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-height: 0;
  }

  .fd-factor-id {
    padding: 2px 6px;
    font-family: var(--font-mono);
    font-size: 12px;
    color: var(--el-color-primary);
    background: rgb(59 130 246 / 8%);
    border-radius: 4px;
  }

  .fd-category-badge {
    display: inline-block;
    padding: 1px 8px;
    font-size: 11px;
    font-weight: 500;
    border-radius: var(--radius-lg);

    &.fd-cat--blue {
      color: #3b82f6;
      background: rgb(59 130 246 / 10%);
    }

    &.fd-cat--green {
      color: var(--art-success);
      background: rgb(34 197 94 / 10%);
    }

    &.fd-cat--purple {
      color: #a855f7;
      background: rgb(168 85 247 / 10%);
    }

    &.fd-cat--orange {
      color: #f97316;
      background: rgb(249 115 22 / 10%);
    }

    &.fd-cat--red {
      color: var(--art-error);
      background: rgb(239 68 68 / 10%);
    }

    &.fd-cat--cyan {
      color: #06b6d4;
      background: rgb(6 182 212 / 10%);
    }

    &.fd-cat--teal {
      color: #14b8a6;
      background: rgb(20 184 166 / 10%);
    }

    &.fd-cat--gray {
      color: #64748b;
      background: rgb(148 163 184 / 10%);
    }
  }

  .fd-code-type {
    font-size: 11px;
    color: var(--art-gray-500, #64748b);
  }

  .fd-formula-cell {
    display: flex;
    gap: 4px;
    align-items: center;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;

    i {
      flex-shrink: 0;
      font-size: 12px;
      color: var(--el-color-primary);
    }

    code {
      overflow: hidden;
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--art-gray-600, #475569);
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  .fd-no-formula {
    color: var(--art-gray-400, #94a3b8);
  }

  .fd-pagination {
    display: flex;
    justify-content: flex-end;
    margin-top: 12px;
  }
</style>
