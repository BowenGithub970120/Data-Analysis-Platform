<template>
  <ElDialog v-model="visible" :title="dialogTitle" width="30%" align-center @close="handleClose">
    <ElForm ref="formRef" :model="form" :rules="rules" label-width="120px" class="pr-6">
      <ElFormItem label="角色名称" prop="roleName">
        <ElInput v-model="form.roleName" placeholder="请输入角色名称" />
      </ElFormItem>
      <ElFormItem label="角色编码" prop="roleCode">
        <ElInput v-model="form.roleCode" placeholder="请输入角色编码" />
      </ElFormItem>
      <ElFormItem label="描述" prop="description">
        <ElInput
          v-model="form.description"
          type="textarea"
          :rows="3"
          placeholder="请输入角色描述"
        />
      </ElFormItem>
      <ElFormItem label="启用">
        <ElSwitch v-model="form.enabled" />
      </ElFormItem>
    </ElForm>
    <template #footer>
      <ElButton @click="handleClose">取消</ElButton>
      <ElButton type="primary" :loading="loading" @click="handleSubmit">提交</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import type { FormInstance, FormRules } from '@/utils/element'

  import { addRole, editRole } from '@/api/system/system-manage'
  import { uniqueValidator } from '@/utils'

  type RoleListItem = Api.SystemManage.RoleListItem

  interface Props {
    modelValue: boolean
    /** 兼容旧传参：'add' | 'edit'，不传则按 roleData 是否存在自动判断 */
    dialogType?: 'add' | 'edit'
    /** 兼容旧传参：当前编辑的角色（编辑模式时必传） */
    roleData?: RoleListItem
    /** index.vue 当前传参：alias of roleData */
    role?: RoleListItem
  }

  interface Emits {
    (e: 'update:modelValue', value: boolean): void
    (e: 'success'): void
    /** index.vue 当前监听：alias of success */
    (e: 'saved'): void
  }

  const props = withDefaults(defineProps<Props>(), {
    modelValue: false,
    dialogType: undefined,
    roleData: undefined,
    role: undefined
  })

  const emit = defineEmits<Emits>()

  /** 统一来源：优先 roleData，其次 role alias */
  const currentRole = computed<RoleListItem | undefined>(() => props.roleData || props.role)

  /** 派生 dialogType：显式传参 > roleData 是否存在 */
  const currentDialogType = computed<'add' | 'edit'>(() => {
    if (props.dialogType) return props.dialogType
    return currentRole.value ? 'edit' : 'add'
  })

  const formRef = ref<FormInstance>()

  const loading = ref(false)

  /**
   * 弹窗显示状态双向绑定
   */
  const visible = computed({
    get: () => props.modelValue,
    set: (value) => emit('update:modelValue', value)
  })

  const roleSummary = computed(() => {
    const roleCode = currentRole.value?.roleCode?.trim()
    const roleName = currentRole.value?.roleName?.trim()
    if (roleCode && roleName) return `${roleCode} · ${roleName}`
    return roleCode || roleName || '新角色'
  })

  const dialogTitle = computed(() =>
    currentDialogType.value === 'add' ? '新增角色' : `编辑角色 · ${roleSummary.value}`
  )

  /**
   * 表单验证规则
   */
  const rules = reactive<FormRules>({
    roleName: [
      { required: true, message: '请输入角色名称', trigger: 'change' },
      { min: 2, max: 20, message: '长度在 2 到 20 个字符', trigger: 'change' }
    ],
    roleCode: [
      { required: true, message: '请输入角色编码', trigger: 'change' },
      { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'change' },
      {
        validator: uniqueValidator({
          table: 'roles',
          field: 'role_code',
          getExcludeId: (): string | undefined => form?.id,
          message: '角色编码已存在'
        }),
        trigger: 'change'
      }
    ],
    description: [{ required: true, message: '请输入角色描述', trigger: 'change' }]
  })

  /**
   * 表单数据
   */
  const form = reactive<RoleListItem>({
    roleName: '',
    roleCode: '',
    roleType: 'user', // 默认为普通用户类型，新增的自定义角色都是 user 类型
    description: '',
    enabled: true
  })

  /**
   * 监听弹窗打开，初始化表单数据
   */
  watch(
    () => props.modelValue,
    (newVal) => {
      if (newVal) initForm()
    }
  )

  /**
   * 监听角色数据变化，更新表单
   */
  watch(
    () => currentRole.value,
    (newData) => {
      if (newData && props.modelValue) initForm()
    },
    { deep: true }
  )

  /**
   * 初始化表单数据
   * 根据弹窗类型填充表单或重置表单
   */
  const initForm = () => {
    const { id, roleName, roleCode, roleType, description, enabled } = currentRole.value ?? {}

    Object.assign(form, {
      id,
      roleName,
      roleCode,
      roleType: roleType || 'user',
      description,
      enabled
    })
  }

  /**
   * 关闭弹窗并重置表单
   */
  const handleClose = () => {
    visible.value = false
    formRef.value?.resetFields()
  }

  /**
   * 提交表单
   * 验证通过后调用接口保存数据
   */
  const handleSubmit = async () => {
    if (!formRef.value) return

    try {
      await formRef.value.validate()
      try {
        loading.value = true
        const { id, ...rest } = toRaw(form)
        const params = {
          ...rest
        }
        if (currentDialogType.value === 'add') {
          await addRole(params)
        } else {
          await editRole({ ...params, id })
        }
      } finally {
        loading.value = false
      }
      emit('success')
      emit('saved')
      handleClose()
    } catch (error) {}
  }
</script>
