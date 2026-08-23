<template>
  <div class="menu-list">
    <ElAlert v-if="isFromFrontendRoutes" type="info" :closable="false" show-icon class="mb-4">
      <template #title>
        <strong>当前显示：前端路由配置</strong>
      </template>
      <div class="space-y-2">
        <p>当前显示的是前端路由文件（src/router/modules）中的菜单结构。</p>
        <p>
          点击
          <strong>检查并同步</strong> 可以对比前后端差异，并将前端路由同步到数据库菜单。<br />
          点击 <strong>查看数据库菜单</strong> 可以查看数据库中已保存的菜单数据。
        </p>
      </div>
    </ElAlert>
    <ElAlert v-else type="success" :closable="false" show-icon class="mb-4">
      <template #title>
        <strong>当前显示：数据库菜单数据</strong>
      </template>
      <div class="space-y-2">
        <p>当前显示的是数据库 <code>sys_menu</code> 表中的菜单数据，可以直接编辑、删除。</p>
        <p>
          点击
          <strong>检查并同步</strong>
          可以用前端路由配置覆盖数据库菜单（会删除数据库中多余的菜单），
          但不会覆盖角色菜单/按钮权限。
        </p>
      </div>
    </ElAlert>

    <ArtTableHeader
      :columns="columnChecks"
      :show-zebra="false"
      :loading="loading"
      @update:columns="$emit('update:columnChecks', $event)"
      @refresh="$emit('refresh')"
    >
      <template #left>
        <AuthButton
          v-ripple
          type="primary"
          perm="iam:menu:sync"
          :loading="syncing"
          @click="$emit('checkAndSync')"
        >
          <template #icon>
            <ArtSvgIcon icon="ri:refresh-line" />
          </template>
          检查并同步
        </AuthButton>
        <AuthButton
          v-if="isFromFrontendRoutes"
          v-ripple
          type="success"
          plain
          perm="iam:menu:view-db"
          :loading="loadingDatabase"
          @click="$emit('loadFromDatabase')"
        >
          <template #icon>
            <ArtSvgIcon icon="ri:database-2-line" />
          </template>
          查看数据库菜单
        </AuthButton>
        <AuthButton
          v-else
          v-ripple
          type="info"
          plain
          perm="iam:menu:view-frontend"
          @click="$emit('loadFrontendRoutes')"
        >
          <template #icon>
            <ArtSvgIcon icon="ri:code-line" />
          </template>
          查看前端路由
        </AuthButton>
        <AuthButton v-ripple type="primary" plain action="add" @click="$emit('addMenu')">
          添加菜单
        </AuthButton>
        <AuthButton
          v-ripple
          type="warning"
          plain
          perm="iam:menu:sync"
          :loading="syncing"
          @click="$emit('syncButtonPermissions')"
        >
          <template #icon>
            <ArtSvgIcon icon="ri:shield-keyhole-line" />
          </template>
          同步按钮权限
        </AuthButton>
        <ElButton v-ripple @click="$emit('toggleExpand')">
          {{ isExpanded ? '收起' : '展开' }}
        </ElButton>
      </template>
    </ArtTableHeader>

    <div class="table-wrapper">
      <ArtTable
        ref="tableRef"
        table-layout="fixed"
        row-key="id"
        :loading="loading"
        :columns="columns"
        :data="filteredTableData"
        :stripe="false"
        :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
        :default-expand-all="false"
      >
        <template #operation="{ row }">
          <div class="flex items-center justify-end gap-1">
            <span v-if="isFromFrontendRoutes" class="text-gray-400 text-sm">仅查看</span>
            <template v-else-if="row.type === 'button'">
              <ArtButtonTable
                type="edit"
                permission="iam:menu:edit"
                @click="$emit('editAuth', row as AppRouteRecord)"
              />
              <ArtButtonTable
                type="delete"
                permission="iam:menu:delete"
                @click="$emit('deleteMenu', row as AppRouteRecord)"
              />
            </template>
            <template v-else>
              <ArtButtonTable
                type="add"
                permission="iam:menu:add"
                title="新增权限"
                @click="$emit('addAuth', row as AppRouteRecord)"
              />
              <ArtButtonTable
                type="edit"
                permission="iam:menu:edit"
                @click="$emit('editMenu', row as AppRouteRecord)"
              />
              <ArtButtonTable
                type="delete"
                permission="iam:menu:delete"
                @click="$emit('deleteMenu', row as AppRouteRecord)"
              />
            </template>
          </div>
        </template>
      </ArtTable>
    </div>

    <!-- 差异检查弹窗 -->
    <ElDialog
      :model-value="diffDialogVisible"
      title="前后端菜单差异对比"
      width="800px"
      align-center
      @update:model-value="$emit('update:diffDialogVisible', $event)"
    >
      <div v-if="diffData" class="diff-dialog-content">
        <div class="stats-row">
          <div class="stat-item">
            <span class="stat-label">前端路由：</span>
            <span class="stat-value">{{ diffData.frontendCount }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">数据库菜单：</span>
            <span class="stat-value">{{ diffData.backendCount }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">差异数量：</span>
            <span class="stat-value" :class="{ 'text-danger': diffData.diffCount > 0 }">
              {{ diffData.diffCount }}
            </span>
          </div>
        </div>

        <ElDivider />

        <div v-if="diffData.frontendOnly.length > 0" class="diff-section">
          <div class="diff-title">
            <ArtSvgIcon icon="ri:add-circle-line" class="text-success" />
            <span>前端独有（将被添加到数据库）</span>
            <ElTag type="success" size="small">{{ diffData.frontendOnly.length }}</ElTag>
          </div>
          <div class="diff-list">
            <div v-for="item in diffData.frontendOnly" :key="item.id" class="diff-item">
              <ArtSvgIcon :icon="item.meta?.icon || 'ri:file-line'" class="item-icon" />
              <span class="item-title">{{ formatMenuTitle(item.meta?.title) }}</span>
              <ElTag size="small">{{ item.type }}</ElTag>
              <span class="item-path">{{ item.path }}</span>
            </div>
          </div>
        </div>

        <div v-if="diffData.backendOnly.length > 0" class="diff-section">
          <div class="diff-title">
            <ArtSvgIcon icon="ri:delete-bin-line" class="text-danger" />
            <span>数据库独有（将被删除）</span>
            <ElTag type="danger" size="small">{{ diffData.backendOnly.length }}</ElTag>
          </div>
          <div class="diff-list">
            <div v-for="item in diffData.backendOnly" :key="item.id" class="diff-item">
              <ArtSvgIcon :icon="item.meta?.icon || 'ri:file-line'" class="item-icon" />
              <span class="item-title">{{ formatMenuTitle(item.meta?.title) }}</span>
              <ElTag size="small">{{ item.type }}</ElTag>
              <span class="item-path">{{ item.path }}</span>
            </div>
          </div>
        </div>

        <div v-if="diffData.diffCount === 0" class="no-diff">
          <ArtSvgIcon icon="ri:checkbox-circle-line" class="success-icon" />
          <div class="success-text">前后端菜单完全一致！</div>
        </div>
      </div>

      <template #footer>
        <ElButton @click="$emit('update:diffDialogVisible', false)">取消</ElButton>
        <ElButton
          v-if="diffData && diffData.diffCount > 0"
          type="primary"
          :loading="syncing"
          @click="$emit('syncAfterCheck')"
        >
          确认同步
        </ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import { ref } from 'vue'
  import { formatMenuTitle } from '@/utils/router'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import type { AppRouteRecord } from '@/types/router'

  defineOptions({ name: 'MenuList' })

  defineProps<{
    isFromFrontendRoutes: boolean
    loading: boolean
    syncing: boolean
    loadingDatabase: boolean
    isExpanded: boolean
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    columnChecks: any
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    columns: any[]
    filteredTableData: AppRouteRecord[]
    diffDialogVisible: boolean
    diffData: {
      frontendCount: number
      backendCount: number
      diffCount: number
      frontendOnly: AppRouteRecord[]
      backendOnly: AppRouteRecord[]
    } | null
  }>()

  defineEmits<{
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    'update:columnChecks': [value: any]
    'update:diffDialogVisible': [value: boolean]
    refresh: []
    checkAndSync: []
    loadFromDatabase: []
    loadFrontendRoutes: []
    addMenu: []
    toggleExpand: []
    editMenu: [row: AppRouteRecord]
    editAuth: [row: AppRouteRecord]
    addAuth: [row: AppRouteRecord]
    deleteMenu: [row: AppRouteRecord]
    syncAfterCheck: []
    syncButtonPermissions: []
  }>()

  const tableRef = ref()

  defineExpose({ tableRef })
</script>

<style scoped lang="scss">
  .menu-list {
    display: flex;
    flex: 1;
    flex-direction: column;
    overflow: hidden;
  }

  .table-wrapper {
    flex: 1;
    margin-bottom: 20px;
    overflow: auto;
  }

  .diff-dialog-content {
    .stats-row {
      display: flex;
      gap: 20px;
      justify-content: space-around;
      margin-bottom: 20px;

      .stat-item {
        text-align: center;

        .stat-label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
        }

        .stat-value {
          margin-left: 8px;
          font-size: 24px;
          font-weight: 600;
          color: var(--el-text-color-primary);

          &.text-danger {
            color: var(--el-color-danger);
          }
        }
      }
    }

    .diff-section {
      margin-bottom: 24px;

      .diff-title {
        display: flex;
        gap: 8px;
        align-items: center;
        margin-bottom: 12px;
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .diff-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        max-height: 300px;
        overflow-y: auto;
      }

      .diff-item {
        display: flex;
        gap: 12px;
        align-items: center;
        padding: 12px;
        background: var(--el-fill-color-light);
        border-radius: 6px;

        .item-icon {
          font-size: 18px;
          color: var(--el-color-primary);
        }

        .item-title {
          font-weight: 500;
          color: var(--el-text-color-primary);
        }

        .item-path {
          margin-left: auto;
          font-family: var(--font-mono);
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
    }

    .no-diff {
      display: flex;
      flex-direction: column;
      gap: 16px;
      align-items: center;
      justify-content: center;
      padding: 40px;

      .success-icon {
        font-size: 64px;
        color: var(--el-color-success);
      }

      .success-text {
        font-size: 18px;
        font-weight: 600;
        color: var(--el-color-success);
      }
    }
  }
</style>
