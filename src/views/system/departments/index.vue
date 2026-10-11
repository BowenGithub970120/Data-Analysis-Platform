<!-- 部门管理页面 -->
<template>
  <div class="art-full-height">
    <DepartmentSearch v-model="form" @search="getData" />

    <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
      <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="refreshData">
        <template #left>
          <ElSpace wrap>
            <AuthButton v-ripple type="primary" plain action="add" @click="handleAdd"
              >新增部门</AuthButton
            >
            <ElButton v-ripple @click="handleExpandAll">展开/折叠</ElButton>
          </ElSpace>
        </template>
      </ArtTableHeader>

      <ArtTable
        ref="artTableRef"
        table-layout="fixed"
        row-key="id"
        :loading="loading"
        :data="data as Record<string, any>[]"
        :columns="columns"
        :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
        default-expand-all
      >
      </ArtTable>
    </ElCard>

    <DepartmentDialog ref="deptDialogRef" @success="getData" />
  </div>
</template>

<script setup lang="tsx">
  import { useTable } from '@/composables'
  import DepartmentSearch from './modules/department-search.vue'
  import DepartmentDialog from './modules/department-dialog.vue'
  import { fetchDepartmentsList, deleteDepartment, type Department } from '@/api/system/department'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import DictTag from '@/components/common/DictTag.vue'
  import { ElMessageBox } from '@/utils/element'
  import { type ColumnOption } from '@/types'
  import { formatWithDayjs } from '@/utils/time'
  import { DictType } from '@/enums/dictEnum'

  defineOptions({ name: 'SystemDepartments' })

  const artTableRef = ref()
  const deptDialogRef = ref()
  const expandAll = ref(true)

  let form = ref({
    deptName: '',
    status: ''
  })

  const { data, columns, columnChecks, loading, getData, refreshData } = useTable({
    core: {
      apiFn: () => handleGetDepartments(),
      immediate: true,
      columnsFactory: (): ColumnOption[] => [
        {
          prop: 'deptName',
          label: '部门名称',
          minWidth: 200
        },
        {
          prop: 'deptCode',
          label: '部门编码',
          width: 150
        },
        {
          prop: 'leader',
          label: '负责人',
          width: 120
        },
        {
          prop: 'phone',
          label: '联系电话',
          width: 150
        },
        {
          prop: 'email',
          label: '邮箱',
          width: 180
        },
        {
          prop: 'sort',
          label: '排序',
          width: 80
        },
        {
          prop: 'status',
          label: '状态',
          width: 100,
          formatter: (row: Department) => {
            return h(DictTag, {
              dictType: DictType.DEPT_STATUS,
              value: row.status || '1'
            })
          }
        },
        {
          prop: 'createdAt',
          label: '创建时间',
          width: 180,
          formatter: (row: Department) => formatWithDayjs(row.createdAt)
        },
        {
          prop: 'operation',
          label: '操作',
          width: 200,
          formatter: (row: Department) =>
            h('div', { class: 'flex gap-1' }, [
              h(ArtButtonTable, {
                type: 'add',
                text: '新增',
                permission: 'iam:dept:add',
                onClick: () => handleAddChild(row)
              }),
              h(ArtButtonTable, {
                type: 'edit',
                permission: 'iam:dept:edit',
                onClick: () => handleEdit(row)
              }),
              h(ArtButtonTable, {
                type: 'delete',
                permission: 'iam:dept:delete',
                onClick: () => handleDelete(row)
              })
            ])
        }
      ]
    }
  })

  const handleGetDepartments = async () => {
    const { deptName, status } = form.value
    const { data: list, total } = await fetchDepartmentsList({ deptName, status })

    // 构建树形结构，useTable 需要 records 字段
    const tree = buildTree(list || [])
    return { records: tree, total, data: tree }
  }

  const buildTree = (list: Department[]): Department[] => {
    const map = new Map<string, Department>()
    const roots: Department[] = []

    // 先创建所有节点的映射
    list.forEach((item) => {
      map.set(item.id!, { ...item, children: [] })
    })

    // 构建树形结构
    list.forEach((item) => {
      const node = map.get(item.id!)!
      if (item.parentId) {
        const parent = map.get(item.parentId)
        if (parent) {
          parent.children = parent.children || []
          parent.children.push(node)
        } else {
          roots.push(node)
        }
      } else {
        roots.push(node)
      }
    })

    return roots
  }

  const handleAdd = () => {
    deptDialogRef.value.handleOpen()
  }

  const handleAddChild = (row: Department) => {
    deptDialogRef.value.handleOpen({ parentId: row.id })
  }

  const handleEdit = (row: Department) => {
    deptDialogRef.value.handleOpen(row)
  }

  const handleDelete = async (row: Department) => {
    try {
      await ElMessageBox.confirm('确定要删除该部门吗？', '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'error'
      })
      await deleteDepartment(row.id!)
      await getData()
    } catch (error: unknown) {
      console.error('[index->handleDelete] error:', error)
      // 用户取消，不做任何操作
    }
  }

  const handleExpandAll = () => {
    expandAll.value = !expandAll.value
    toggleRowExpansion(data.value, expandAll.value)
  }

  const toggleRowExpansion = (rows: Department[], expand: boolean) => {
    rows.forEach((row) => {
      artTableRef.value?.elTableRef?.toggleRowExpansion(row, expand)
      if (row.children && row.children.length > 0) {
        toggleRowExpansion(row.children, expand)
      }
    })
  }
</script>

<style scoped></style>
