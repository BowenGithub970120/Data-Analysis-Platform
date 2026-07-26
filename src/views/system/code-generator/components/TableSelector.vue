<template>
  <div class="table-selector">
    <!-- 搜索栏 -->
    <div class="mb-4 flex gap-3">
      <el-input
        v-model="keyword"
        placeholder="搜索表名..."
        clearable
        class="w-64"
        @input="handleSearch"
      >
        <template #prefix>
          <Search class="w-4 h-4" />
        </template>
      </el-input>
      <el-button type="primary" :loading="loading" @click="loadTables">
        <RefreshCw v-if="!loading" class="w-4 h-4 mr-1" />
        刷新
      </el-button>
    </div>

    <!-- 表列表 -->
    <el-table
      v-loading="loading"
      :data="tableList"
      highlight-current-row
      @row-click="handleRowClick"
    >
      <el-table-column prop="table_name" label="表名" min-width="180">
        <template #default="{ row }">
          <div class="flex items-center gap-2">
            <Coin class="w-4 h-4 text-primary" />
            <span class="font-mono">{{ row.table_name }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="table_comment" label="说明" min-width="200" />
      <el-table-column label="操作" width="120" align="center">
        <template #default="{ row }">
          <el-button type="primary" size="small" link @click.stop="$emit('select', (row as any))">
            选择
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="mt-4 flex justify-end">
      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        @current-change="loadTables"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { Search, Refresh, Coin } from '@element-plus/icons-vue'
  import { getTableSelect } from '@/api/system/code-generator'
  import type { TableInfo } from '@/api/system/code-generator'

  defineOptions({ name: 'TableSelector' })

  const emit = defineEmits<{
    select: [table: TableInfo]
  }>()

  // 状态
  const keyword = ref('')
  const loading = ref(false)
  const tableList = ref<TableInfo[]>([])
  const page = ref(1)
  const pageSize = ref(20)
  const total = ref(0)

  // 搜索防抖
  let searchTimer: ReturnType<typeof setTimeout> | null = null
  function handleSearch() {
    if (searchTimer) clearTimeout(searchTimer)
    searchTimer = setTimeout(() => {
      page.value = 1
      loadTables()
    }, 300)
  }

  // 行点击
  function handleRowClick(row: TableInfo) {
    emit('select', row)
  }

  // 加载表列表
  async function loadTables() {
    loading.value = true
    try {
      const res = await getTableSelect(keyword.value || undefined)
      if (res.code === 200 && res.data) {
        tableList.value = res.data as TableInfo[]
        total.value = (res.data as TableInfo[]).length
      }
    } catch (e) {
      console.error('加载表列表失败:', e)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadTables()
  })
</script>
