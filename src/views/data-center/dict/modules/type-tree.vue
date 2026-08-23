<template>
  <ElCard class="tree-card art-card-xs flex flex-col h-full mt-0" shadow="never">
    <template #header>
      <div class="flex gap-3">
        <ElInput v-model="tree.name" placeholder="输入名称" clearable @input="debounceFetch">
        </ElInput>
        <ElButton type="primary" @click="handleAdd">
          <ArtSvgIcon icon="ri:add-fill" />
        </ElButton>
      </div>
    </template>

    <ElScrollbar v-loading="tree.loading">
      <ElTree
        ref="treeRef"
        :data="tree.data"
        :props="tree.props"
        node-key="id"
        default-expand-all
        highlight-current
        @node-click="handleNodeClick"
      >
        <template #default="{ data }">
          <div class="tree-node">
            <div class="label">
              {{ data.name ?? 'unknown' }}
            </div>
            <div class="do" :class="{ '!inline-block': treeRef?.getCurrentKey?.() === data.id }">
              <ElTag type="primary" class="mr-2">
                {{ data.code }}
              </ElTag>
              <ElButton size="small" circle type="success" @click.stop="handleEdit(data)">
                <ArtSvgIcon icon="ri:pencil-line" />
              </ElButton>
              <ElPopconfirm
                title="是否删除数据？"
                confirm-button-text="确认"
                cancel-button-text="取消"
                @confirm.stop="handleDelete(data)"
              >
                <template #reference>
                  <ElButton size="small" circle type="danger">
                    <ArtSvgIcon icon="ri:delete-bin-5-line" />
                  </ElButton>
                </template>
              </ElPopconfirm>
            </div>
          </div>
        </template>
      </ElTree>
    </ElScrollbar>
  </ElCard>
  <DictTypeDialog ref="dictTypeDialogRef" @success="handleSuccess" />
</template>

<script setup lang="ts">
  import DictTypeDialog from './dict-type-dialog.vue'
  import { deleteDictType, fetchGetDictTypeList } from '@/api/other/data-center'
  import { debounce } from 'lodash-es'

  const emits = defineEmits(['tree-node-click'])
  type DictListItem = Api.DataCenter.DictListItem

  const debounceFetch = debounce(() => handleNameChange(), 500)
  const dictTypeDialogRef = ref()
  const treeRef = ref()
  const tree = ref({
    name: '',
    data: [],
    loading: false,
    props: {
      children: 'children',
      label: 'name'
    }
  })

  const getCurrentDictType = computed(() => treeRef.value?.getCurrentNode() ?? {})

  const handleNodeClick = (data: DictListItem) => {
    emits('tree-node-click', data)
  }

  const handleDelete = async (row: DictListItem) => {
    await deleteDictType(row?.id as string)
    await handleGetDictTypeList()
  }
  const handleEdit = async (data: DictListItem) => {
    dictTypeDialogRef.value.handleOpen(data)
  }
  const handleAdd = async () => {
    dictTypeDialogRef.value.handleOpen()
  }

  const handleSuccess = () => {
    handleGetDictTypeList()
  }

  const handleNameChange = () => {
    handleGetDictTypeList()
  }
  const handleGetDictTypeList = async () => {
    try {
      tree.value.loading = true
      const { name } = unref(tree)
      const params = { name }
      const res = await fetchGetDictTypeList(params as DictListItem)
      // 兼容本地接口 { records } 和 Supabase { data } 两种格式
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const list = (res as any)?.records ?? (res as any)?.data ?? []
      tree.value = {
        ...unref(tree),
        data: list
      }
    } finally {
      tree.value.loading = false
    }
  }
  onMounted(() => {
    handleGetDictTypeList()
  })

  defineExpose({
    getCurrentDictType
  })
</script>

<style scoped lang="scss">
  .el-card {
    :deep(.el-card__header) {
      padding: 12px;
      border-bottom: 0;
    }

    :deep(.el-card__body) {
      flex: 1;
      min-height: 0;
      padding: 0 12px;
    }

    .el-tree {
      height: 100%;

      :deep(.el-tree-node__content) {
        height: 35px;
        margin-top: 0.125rem;
        border-radius: var(--radius-xs);
      }

      .tree-node {
        position: relative;
        display: flex;
        align-items: center;
        justify-content: space-between;
        width: 100%;
        height: 100%;
        padding-right: 0.5rem;

        .label {
          display: flex;
          column-gap: 0.375rem;
          align-items: center;
          height: 100%;
        }

        .do {
          position: absolute;
          right: 0.75rem;
          display: none;
        }
      }

      .tree-node:hover .do {
        display: inline-block;
      }
    }
  }
</style>
