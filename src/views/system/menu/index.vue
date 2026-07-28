<!-- 菜单管理页面 -->
<template>
  <div class="menu-page art-full-height">
    <div class="page-header mb-4">
      <h1 class="page-title">菜单管理</h1>
      <p class="page-desc">管理侧栏菜单与路由、目录/菜单/按钮及角色权限分配</p>
    </div>

    <ArtSearchBar
      v-model="formFilters"
      :items="formItems"
      :show-expand="false"
      @reset="handleReset"
      @search="handleSearch"
    />

    <ElCard class="art-table-card menu-table-card" shadow="never">
      <MenuList
        ref="menuListRef"
        :is-from-frontend-routes="isFromFrontendRoutes"
        :loading="loading"
        :syncing="syncing"
        :loading-database="loadingDatabase"
        :is-expanded="isExpanded"
        :column-checks="columnChecks"
        :columns="columns"
        :filtered-table-data="filteredTableData"
        :diff-dialog-visible="diffDialogVisible"
        :diff-data="diffData"
        @update:column-checks="columnChecks = $event"
        @update:diff-dialog-visible="diffDialogVisible = $event"
        @refresh="handleRefresh"
        @check-and-sync="handleCheckAndSync"
        @load-from-database="handleLoadFromDatabase"
        @load-frontend-routes="loadFrontendRoutes"
        @add-menu="handleAddMenu"
        @toggle-expand="toggleExpand"
        @edit-menu="handleEditMenu"
        @edit-auth="handleEditAuth"
        @add-auth="handleAddAuth"
        @delete-menu="handleDeleteMenu"
        @sync-after-check="handleSyncAfterCheck"
        @sync-button-permissions="handleSyncButtonPermissions"
      />

      <MenuDialog
        ref="menuDialogRef"
        v-model:visible="dialogVisible"
        :edit-data="editData"
        :lock-type="lockMenuType"
        @submit="handleSubmit as any"
      />
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref, onMounted, nextTick } from 'vue'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import MenuList from './MenuList.vue'
  import MenuDialog from './modules/menu-dialog.vue'
  import { useMenuData } from './useMenuData'
  import type { AppRouteRecord } from '@/types/router'

  defineOptions({ name: 'SystemMenu' })

  const {
    loading,
    isExpanded,
    syncing,
    loadingDatabase,
    isFromFrontendRoutes,
    diffDialogVisible,
    diffData,
    dialogVisible,
    editData,
    lockMenuType,
    formFilters,
    formItems,
    columnChecks,
    columns,
    tableData,
    filteredTableData,
    treeUtils,
    loadFrontendRoutes,
    handleLoadFromDatabase,
    handleCheckAndSync,
    handleSyncAfterCheck,
    handleSyncButtonPermissions,
    handleSubmit,
    handleDeleteMenu,
    handleReset,
    handleSearch,
    handleRefresh
  } = useMenuData()

  const menuListRef = ref()
  const menuDialogRef = ref()

  onMounted(() => {
    loadFrontendRoutes()
  })

  const handleAddMenu = (): void => {
    editData.value = undefined
    lockMenuType.value = false
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      menuTree: tableData.value
    })
  }

  const handleAddAuth = (row: AppRouteRecord): void => {
    editData.value = undefined
    lockMenuType.value = false
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
    dialogVisible.value = true
  }

  const handleEditMenu = (row: AppRouteRecord): void => {
    editData.value = row
    lockMenuType.value = true
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
  }

  const handleEditAuth = (row: AppRouteRecord): void => {
    editData.value = row
    lockMenuType.value = false
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
  }

  const toggleExpand = (): void => {
    isExpanded.value = !isExpanded.value
    nextTick(() => {
      const elTableRef = menuListRef.value?.tableRef?.elTableRef
      if (elTableRef && filteredTableData.value) {
        const processRows = (rows: AppRouteRecord[]) => {
          rows.forEach((row) => {
            if (row.children?.length) {
              elTableRef.toggleRowExpansion(row, isExpanded.value)
              processRows(row.children)
            }
          })
        }
        processRows(filteredTableData.value as unknown as AppRouteRecord[])
      }
    })
  }
</script>

<style scoped lang="scss">
  .menu-page {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 0;
    overflow: hidden;
  }

  .page-header {
    flex-shrink: 0;

    .page-title {
      margin: 0;
      font-size: 20px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .page-desc {
      margin: 8px 0 0;
      font-size: 14px;
      color: var(--el-text-color-secondary);
    }
  }

  .art-table-card {
    display: flex;
    flex: 1;
    flex-direction: column;
    overflow: hidden;

    :deep(.el-card__body) {
      display: flex;
      flex: 1;
      flex-direction: column;
      overflow: auto;
    }
  }

  .menu-table-card {
    :deep(.el-card__body) {
      padding-bottom: 20px;
    }
  }
</style>
