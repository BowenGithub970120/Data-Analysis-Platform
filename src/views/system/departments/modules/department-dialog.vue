<!-- 部门编辑对话框 -->
<template>
  <ElDialog
    v-model="dialog.visible"
    :title="isEdit ? '编辑部门' : '新增部门'"
    width="600px"
    align-center
    destroy-on-close
    @close="handleClose"
  >
    <ArtForm
      ref="formRef"
      v-model="form.data as Record<string, any>"
      :items="formItems"
      :rules="form.rules"
      :span="24"
      label-width="100px"
      :show-reset="false"
      :show-submit="false"
    >
    </ArtForm>
    <template #footer>
      <span class="dialog-footer">
        <ElButton @click="handleClose">取 消</ElButton>
        <ElButton type="primary" :loading="dialog.loading" @click="handleSubmit">确 定</ElButton>
      </span>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import ArtForm from '@/components/core/forms/art-form/index.vue'
  import type { FormItem } from '@/components/core/forms/art-form/index.vue'
  import type { FormRules } from '@/utils/element'
  import { cloneDeep } from 'lodash-es'
  import {
    addDepartment,
    updateDepartment,
    fetchDepartmentsList,
    type Department
  } from '@/api/system/department'

  const emits = defineEmits(['success'])

  const formRef = ref<HTMLFormElement>()

  const dialog = ref({
    visible: false,
    loading: false
  })

  const dataDefault: Partial<Department> = {
    parentId: '',
    deptName: '',
    deptCode: '',
    leader: '',
    phone: '',
    email: '',
    sort: 0,
    status: '1',
    description: ''
  }

  // 部门树数据（响应式）
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const treeData = ref<any[]>([])

  // 用 reactive 包裹 form，保证嵌套属性 parentId 变化时 formItems computed 始终响应
  let form = reactive({
    data: cloneDeep(dataDefault) as Partial<Department>,
    rules: {
      deptName: [{ required: true, message: '部门名称不能为空', trigger: 'change' }]
    } as FormRules
  })

  // items 用 computed 才能响应 form.data.parentId 的变化
  // ElTreeSelect 的 modelValue 直接取自 form.data.parentId
  const formItems = computed<FormItem[]>(() => [
    {
      label: '上级部门',
      key: 'parentId',
      type: 'treeselect',
      props: {
        placeholder: '请选择上级部门',
        clearable: true,
        modelValue: form.data.parentId,
        'onUpdate:modelValue': (val: string) => {
          form.data.parentId = val || ''
        },
        data: () => treeData.value,
        props: {
          label: 'deptName',
          value: 'id',
          children: 'children'
        },
        checkStrictly: true
      }
    },
    {
      label: '部门名称',
      key: 'deptName',
      type: 'input',
      props: {
        placeholder: '请输入部门名称',
        clearable: true
      }
    },
    {
      label: '部门编码',
      key: 'deptCode',
      type: 'input',
      props: {
        placeholder: '请输入部门编码',
        clearable: true
      }
    },
    {
      label: '负责人',
      key: 'leader',
      type: 'input',
      props: {
        placeholder: '请输入负责人',
        clearable: true
      }
    },
    {
      label: '联系电话',
      key: 'phone',
      type: 'input',
      props: {
        placeholder: '请输入联系电话',
        clearable: true
      }
    },
    {
      label: '邮箱',
      key: 'email',
      type: 'input',
      props: {
        placeholder: '请输入邮箱',
        clearable: true
      }
    },
    {
      label: '排序',
      key: 'sort',
      type: 'input-number',
      props: {
        placeholder: '请输入排序',
        min: 0
      }
    },
    {
      label: '状态',
      key: 'status',
      type: 'radiogroup',
      props: {
        options: [
          { label: '正常', value: '1' },
          { label: '停用', value: '2' }
        ]
      }
    },
    {
      label: '描述',
      key: 'description',
      type: 'input',
      props: {
        placeholder: '请输入描述',
        type: 'textarea',
        rows: 3,
        clearable: true
      }
    }
  ])

  const handleOpen = async (data: Partial<Department> = {}) => {
    // 先加载树数据，确保树节点就绪后再设置 parentId
    await loadDepartmentTree()

    // 设置表单初始值（parentId 来自 data，树已加载后可正确显示名称）
    // 逐属性赋值保证 reactive 响应式正常触发
    const newData = { ...cloneDeep(dataDefault), ...data }
    Object.assign(form.data, newData)

    dialog.value = {
      ...unref(dialog),
      visible: true
    }
  }

  const loadDepartmentTree = async () => {
    try {
      const { data: list } = await fetchDepartmentsList()
      treeData.value = buildTree(list || [])
    } catch (err) {
      console.error('[部门] 加载部门树失败', err)
      treeData.value = []
    }
  }

  interface DeptTreeNode extends Department {
    value: string
    label: string
    children: DeptTreeNode[]
  }

  const buildTree = (list: Department[]): DeptTreeNode[] => {
    const map = new Map<string, DeptTreeNode>()
    const roots: DeptTreeNode[] = []

    list.forEach((item) => {
      map.set(item.id!, {
        ...item,
        value: String(item.id),
        label: item.deptName,
        children: []
      })
    })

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

  const handleClose = () => {
    handleResetFields()
    dialog.value = {
      ...unref(dialog),
      visible: false
    }
  }

  const handleResetFields = () => {
    Object.assign(form.data, cloneDeep(dataDefault))
  }

  const handleSubmit = async () => {
    if (!formRef.value) return

    try {
      await formRef.value.validate()
      try {
        dialog.value.loading = true
        const { data } = form

        if (!isEdit.value) {
          await addDepartment({
            deptName: data.deptName || '',
            deptCode: data.deptCode || '',
            parentId: data.parentId,
            leader: data.leader,
            phone: data.phone,
            email: data.email,
            status: data.status,
            description: data.description
          })
          ElMessage.success('添加成功')
        } else {
          await updateDepartment(data.id!, data)
          ElMessage.success('更新成功')
        }
        emits('success')
        handleClose()
      } finally {
        dialog.value.loading = false
      }
    } catch (_error) {}
  }

  defineExpose({
    handleOpen
  })

  const isEdit = computed(() => !!form.data?.id)
</script>

<style scoped lang="scss"></style>
