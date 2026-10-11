<!-- 左树右表示例页面 -->
<template>
  <div class="art-full-height">
    <div class="box-border flex gap-4 h-full max-md:block max-md:gap-0 max-md:h-auto">
      <div class="flex-shrink-0 w-58 h-full max-md:w-full max-md:h-auto max-md:mb-5">
        <TypeTree ref="typeTreeRef" @tree-node-click="getData" />
      </div>

      <div class="flex flex-col flex-grow min-w-0">
        <DictSearch v-model="form" @search="getData" />

        <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
          <ArtTableHeader
            :columns="(columnChecks as ColumnOption<any>[])"
            :loading="loading"
            @refresh="refreshData"
            @update:columns="(val: ColumnOption<any>[]) => columnChecks = val"
          >
            <template #left>
              <ElSpace wrap>
                <ElButton v-ripple v-auth="'data:dict:add'" type="primary" plain @click="handleAdd"
                  >新增
                </ElButton>
                <ElButton
                  v-ripple
                  v-auth="'data:dict:batchDelete'"
                  :disabled="isEmpty(tableSelections)"
                  type="danger"
                  plain
                  @click="handleDeleteBatch"
                  >删除
                </ElButton>
              </ElSpace>
            </template>
          </ArtTableHeader>

          <ArtTable
            ref="artTableRef"
            table-layout="fixed"
            row-key="id"
            :loading="loading"
            :data="data as Record<string, any>[]"
            :columns="columns as any"
            :pagination="pagination"
            @pagination:size-change="handleSizeChange"
            @pagination:current-change="handleCurrentChange"
          >
          </ArtTable>
        </ElCard>
      </div>
    </div>
    <DictDialog ref="dictDialogRef" @success="getData"></DictDialog>
  </div>
</template>

<script setup lang="tsx">
  import { useTable } from '@/composables'
  import DictSearch from './modules/dict-search.vue'
  import TypeTree from './modules/type-tree.vue'
  import DictDialog from './modules/dict-dialog.vue'
  import { fetchGetDictListByTypeId, deleteDict, deleteDictBatch } from '@/api/other/data-center'
  import { isEmpty } from 'lodash-es'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import ArtDictTag from '@/components/core/dict/art-dict-tag/index.vue'
  import { ElMessageBox } from '@/utils/element'
  import { DictType } from '@/enums/dictEnum'
  import { type ColumnOption } from '@/types'

  defineOptions({ name: 'DataCenterDict' })

  type DictListItem = Api.DataCenter.DictListItem

  const artTableRef = ref()
  const typeTreeRef = ref()
  const dictDialogRef = ref()

  // 表单搜索初始值
  let form = ref<Partial<DictListItem>>({
    label: '',
    code: '',
    i18nScope: '',
    status: ''
  })

  const {
    data,
    columns,
    columnChecks,
    loading,
    pagination,
    getData,
    refreshData,
    handleSizeChange,
    handleCurrentChange
  } = useTable({
    core: {
      apiFn: () => handleGetDictListByTypeId(),
      immediate: false,
      apiParams: {
        current: 1,
        size: 20
      },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      columnsFactory: (): ColumnOption<any>[] => [
        {
          type: 'selection'
        },
        {
          prop: 'label',
          label: '字典名称'
        },
        {
          prop: 'code',
          label: '字典编码'
        },
        {
          prop: 'value',
          label: '字典值'
        },
        {
          prop: 'i18nScope',
          label: '国际化范围',
          formatter: (row: DictListItem) => {
            return h(ArtDictTag, {
              dictType: DictType.I18N_SCOPE,
              value: row.i18nScope
            })
          }
        },
        {
          prop: 'status',
          label: '状态',
          formatter: (row: DictListItem) => {
            return h(ArtDictTag, {
              dictType: DictType.STATUS,
              value: row.status
            })
          }
        },
        {
          prop: 'color',
          label: '文字颜色'
        },
        {
          prop: 'sort',
          label: '排序'
        },
        {
          prop: 'operation',
          label: '操作',
          width: 120,
          formatter: (row: DictListItem) =>
            h('div', [
              h(ArtButtonTable, {
                type: 'edit',
                permission: 'data:dict:edit',
                onClick: () => handleEdit(row)
              }),
              h(ArtButtonTable, {
                type: 'delete',
                permission: 'data:dict:delete',
                onClick: () => handleDelete(row)
              })
            ])
        }
      ]
    }
  })

  const tableSelections = computed(() => {
    const { elTableRef = null } = artTableRef.value ?? {}
    return elTableRef?.getSelectionRows() ?? []
  })

  const handleAdd = () => {
    const currentDictType = typeTreeRef.value.getCurrentDictType
    if (isEmpty(currentDictType)) {
      return ElMessage.warning('请选择字典类型')
    }
    dictDialogRef.value.handleOpen({
      typeId: currentDictType.id,
      dictTypeName: currentDictType.name
    })
  }
  const handleEdit = (row: DictListItem) => {
    const currentDictType = typeTreeRef.value.getCurrentDictType
    dictDialogRef.value.handleOpen({
      ...row,
      dictTypeName: currentDictType.name
    })
  }

  const handleDeleteBatch = async () => {
    const ids: string[] = tableSelections.value?.map((item: DictListItem) => item.id)
    try {
      await ElMessageBox.confirm(`确定要删除选中字典项吗？`, '删除字典项', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      })
      await deleteDictBatch(ids)
      await getData()
    } catch (error: unknown) {
      console.error('[index->handleDeleteBatch] error:', error)
      // 用户取消，不做任何操作
    }
  }
  const handleDelete = async (row: DictListItem) => {
    try {
      await ElMessageBox.confirm(`确定要删除该字典项吗？`, '删除字典项', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      })
      await deleteDict(row.id as string)
      await getData()
    } catch (error: unknown) {
      console.error('[index->handleDelete] error:', error)
      // 用户取消，不做任何操作
    }
  }

  const handleGetDictListByTypeId = async () => {
    const currentDictType = typeTreeRef.value.getCurrentDictType
    if (isEmpty(currentDictType)) {
      return false
    }
    return await fetchGetDictListByTypeId(currentDictType.id as string)
  }
</script>

<style scoped></style>
