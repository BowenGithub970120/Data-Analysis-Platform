<template>
  <ElDialog
    v-model="dialogVisible"
    :title="dialogType === 'add' ? '添加用户' : '编辑用户'"
    width="60%"
    align-center
    @close="handleClose"
  >
    <ElForm ref="formRef" :model="formData" :rules="rules" label-width="100px" class="pr-4">
      <ElRow>
        <ElCol :xs="24" :sm="24" :lg="24">
          <ElFormItem label="图像" prop="avatar">
            <ArtUploadImage v-model="formData.avatar" />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="用户名" prop="userName">
            <ElInput v-model="formData.userName" placeholder="请输入用户名" />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="昵称" prop="nickName">
            <ElInput v-model="formData.nickName" placeholder="请输入昵称" />
          </ElFormItem>
        </ElCol>

        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="手机号" prop="userPhone">
            <ElInput v-model="formData.userPhone" placeholder="请输入手机号" />
          </ElFormItem>
        </ElCol>
        <ElCol v-if="dialogType === 'add'" :xs="24" :sm="24" :lg="12">
          <ElFormItem label="邮箱" prop="userEmail">
            <ElInput v-model="formData.userEmail" placeholder="请输入邮箱" />
          </ElFormItem>
        </ElCol>

        <template v-if="dialogType === 'add'">
          <ElCol :xs="24" :sm="24" :lg="12">
            <ElFormItem label="密码" prop="password">
              <ElInput
                v-model.trim="formData.password"
                placeholder="请输入密码"
                type="password"
                autocomplete="off"
                show-password
              />
            </ElFormItem>
          </ElCol>
          <ElCol :xs="24" :sm="24" :lg="12">
            <ElFormItem label="确认密码" prop="confirmPassword">
              <ElInput
                v-model.trim="formData.confirmPassword"
                placeholder="请再次输入密码"
                type="password"
                autocomplete="off"
                show-password
              />
            </ElFormItem>
          </ElCol>
        </template>
        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="性别" prop="userGender">
            <ElSelect v-model="formData.userGender" placeholder="请选择性别">
              <ElOption
                v-for="item in sexOptions"
                :key="String(item.value)"
                :value="String(item.value)"
                :label="item.label"
              ></ElOption>
            </ElSelect>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="所属部门" prop="deptId">
            <ElTreeSelect
              v-model="formData.deptId"
              :data="departmentTree"
              placeholder="请选择所属部门"
              clearable
              check-strictly
              :props="{
                label: 'deptName',
                value: 'id',
                children: 'children'
              } as Record<string, string>"
            />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="12">
          <ElFormItem label="用户角色" prop="roleId">
            <ElSelect v-model="formData.roleId" clearable>
              <ElOption
                v-for="item in roleOptions"
                :key="item.id"
                :value="item.id ?? ''"
                :label="item.roleName"
              >
                <span>{{ item.roleName }}</span>
                <span style="float: right; font-size: 13px; color: var(--el-text-color-secondary)">
                  {{ item.roleCode }}
                </span>
              </ElOption>
            </ElSelect>
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="24">
          <ElFormItem label="备注" prop="remark">
            <ElInput
              v-model.trim="formData.remark"
              placeholder="请输入备注"
              type="textarea"
              :rows="3"
            />
          </ElFormItem>
        </ElCol>
        <ElCol :xs="24" :sm="24" :lg="24">
          <ElFormItem label="状态" prop="status">
            <ElRadioGroup v-model="formData.status">
              <ElRadio
                v-for="{ label, value } in getDictMap.status"
                :key="value"
                :value="value"
                :label="label"
              />
            </ElRadioGroup>
          </ElFormItem>
        </ElCol>
      </ElRow>
    </ElForm>

    <template #footer>
      <div class="dialog-footer">
        <ElButton @click="handleClose">取消</ElButton>
        <ElButton type="primary" :loading="loading" @click="handleSubmit">提交</ElButton>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="tsx">
  import ArtUploadImage from '@/components/core/forms/art-upload-image/index.vue'
  import type { FormInstance, FormRules } from '@/utils/element'
  import { useI18n } from 'vue-i18n'
  import { cloneDeep, isEmpty } from 'lodash-es'
  import { useUserStore } from '@/store/modules/user'
  import { toRef } from 'vue'
  import { addUser, editUser, fetchGetEnableRoleList } from '@/api/system/system-manage'
  import { fetchDepartmentsList, type Department } from '@/api/system/department'

  type UserListItem = Api.SystemManage.UserListItem
  type RoleListItem = Api.SystemManage.RoleListItem
  type UserFormData = Omit<UserListItem, 'password' | 'confirmPassword' | 'userRoles'> & {
    password: string
    confirmPassword: string
    userRoles: string[]
  }

  const userStore = useUserStore()
  const getDictMap = toRef(userStore, 'getDictMap')
  const { t } = useI18n()

  // 部门树数据
  const departmentTree = ref<Department[]>([])

  // 角色选项
  const roleOptions = ref<RoleListItem[]>([])

  /** 性别选项：优先用数据字典 sex，无数据时兜底为 男/女，value 统一为字符串以便与 formData.userGender 匹配 */
  const sexOptions = computed(() => {
    const list = getDictMap.value?.sex
    if (Array.isArray(list) && list.length > 0) {
      return list.map((item: { value?: unknown; label?: string }) => ({
        value: String(item.value ?? ''),
        label: item.label ?? String(item.value ?? '')
      }))
    }
    return [
      { value: '1', label: '男' },
      { value: '2', label: '女' }
    ]
  })

  interface Props {
    visible: boolean
    type: string
    userData?: Partial<Api.SystemManage.UserListItem>
  }

  interface Emits {
    (e: 'update:visible', value: boolean): void
    (e: 'submit'): void
  }

  const props = defineProps<Props>()
  const emit = defineEmits<Emits>()

  // 对话框显示控制
  const dialogVisible = computed({
    get: () => props.visible,
    set: (value) => emit('update:visible', value)
  })

  const loading = ref(false)

  const dialogType = computed(() => props.type)

  //  定义表单初始值常量（统一管理默认值，方便重置）
  const DEFAULT_FORM_DATA: UserFormData = {
    avatar: null,
    userName: '',
    nickName: '',
    userPhone: '',
    userGender: '1', // 默认性别男
    userEmail: '',
    password: '',
    confirmPassword: '',
    roleId: undefined,
    deptId: '',
    remark: '',
    status: '1',
    userRoles: []
  }

  // 表单实例
  const formRef = ref<FormInstance>()

  // 表单数据
  const formData: UserFormData = reactive(cloneDeep(DEFAULT_FORM_DATA))

  /**
   * 加载部门树
   */
  const loadDepartmentTree = async () => {
    try {
      const { data: list } = await fetchDepartmentsList()
      departmentTree.value = buildTree(list || [])
    } catch (error) {
      console.error('加载部门树失败:', error)
      departmentTree.value = []
    }
  }

  /**
   * 加载角色列表
   */
  const loadRoleOptions = async () => {
    try {
      const { data } = await fetchGetEnableRoleList()
      roleOptions.value = (data as RoleListItem[]) || []
    } catch (error) {
      console.error('加载角色列表失败:', error)
      roleOptions.value = []
    }
  }

  /**
   * 构建部门树
   */
  const buildTree = (list: Department[]): Department[] => {
    const map = new Map<string, Department>()
    const roots: Department[] = []

    list.forEach((item) => {
      map.set(item.id!, { ...item, children: [] })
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

  // 表单验证规则（动态规则，根据对话框类型调整）
  const rules = computed<FormRules>(() => {
    const baseRules: FormRules = {
      userName: [{ min: 2, max: 20, message: '长度在 2 到 20 个字符', trigger: 'change' }],
      userPhone: [
        { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号格式', trigger: 'change' }
      ],
      userEmail: [{ required: true, type: 'email', message: '请输入正确的邮箱', trigger: 'change' }]
    }

    // 只在新增模式下验证密码
    if (dialogType.value === 'add') {
      baseRules.password = [
        { required: true, validator: validatePassword, trigger: 'change' },
        { min: 6, message: t('register.rule.passwordLength'), trigger: 'change' }
      ]
      baseRules.confirmPassword = [
        { required: true, validator: validateConfirmPassword, trigger: 'change' }
      ]
    }

    return baseRules
  })

  /**
   * 验证密码
   * 当密码输入后，如果确认密码已填写，则触发确认密码的验证
   */
  function validatePassword(_rule: unknown, value: string, callback: (error?: Error) => void) {
    if (!value) {
      callback(new Error(t('register.placeholder.password')))
      return
    }

    if (formData.confirmPassword) {
      formRef.value?.validateField('confirmPassword')
    }

    callback()
  }

  /**
   * 验证确认密码
   * 检查确认密码是否与密码一致
   */
  function validateConfirmPassword(
    _rule: unknown,
    value: string,
    callback: (error?: Error) => void
  ) {
    if (!value) {
      callback(new Error(t('register.rule.confirmPasswordRequired')))
      return
    }

    if (value !== formData.password) {
      callback(new Error(t('register.rule.passwordMismatch')))
      return
    }

    callback()
  }

  /**
   * 重置表单到初始状态（核心优化：全量重置）
   */
  const resetFields = async () => {
    // 遍历初始值，重置每个属性，确保无残留
    Object.keys(DEFAULT_FORM_DATA).forEach((key) => {
      const k = key as keyof typeof DEFAULT_FORM_DATA
      ;(formData as Record<string, unknown>)[k] = cloneDeep(DEFAULT_FORM_DATA)[k]
    })
    await nextTick()
    formRef.value?.resetFields()
  }

  /**
   * 初始化表单数据
   * 根据对话框类型（新增/编辑）填充表单
   */
  const initFormData = () => {
    if (!isEmpty(props.userData)) {
      const {
        id,
        avatar,
        userName,
        nickName,
        userPhone,
        userGender,
        userEmail,
        roleId,
        deptId,
        remark,
        status,
        authUserId
      } = props.userData ?? {}

      const formValues = {
        id,
        avatar,
        userName,
        nickName,
        userPhone,
        userEmail,
        userGender: userGender != null ? String(userGender) : '1',
        roleId: roleId ?? undefined,
        deptId,
        remark,
        status,
        authUserId
      }

      Object.assign(formData, formValues)
    }
  }

  /**
   * 监听对话框状态变化
   * 当对话框打开时初始化表单数据并清除验证状态
   */
  watch(
    () => [props.visible, props.type, props.userData],
    ([visible]) => {
      if (visible) {
        // 加载下拉选项数据
        loadDepartmentTree()
        loadRoleOptions()

        nextTick(() => {
          if (dialogType.value === 'edit') {
            // 编辑模式：先填充数据，再清除验证状态
            initFormData()
            nextTick(() => {
              formRef.value?.clearValidate()
            })
          } else {
            // 新增模式：重置表单
            resetFields()
          }
        })
      }
    },
    { immediate: true }
  )

  const handleClose = () => {
    dialogVisible.value = false
    resetFields()
  }
  /**
   * 提交表单
   * 验证通过后触发提交事件
   */
  const handleSubmit = () => {
    if (!formRef.value) return
    formRef.value.validate(async (valid) => {
      if (valid) {
        try {
          loading.value = true
          const { id, userEmail, password, authUserId, confirmPassword, deptId, ...rest } = toRaw(
            formData
          ) as UserFormData

          // 构建提交参数
          const params = {
            userEmail,
            deptId: deptId || undefined,
            ...rest,
            password,
            confirmPassword
          } as UserFormData

          if (dialogType.value === 'add') {
            // 新增时需要密码
            params.password = password
            params.confirmPassword = confirmPassword
            await addUser(params as UserListItem)
          } else {
            // 编辑时不需要密码，但需要 id 和 authUserId
            await editUser({
              ...params,
              id,
              authUserId,
              password: '',
              confirmPassword: '',
              userRoles: params.userRoles ?? []
            } as UserListItem)
          }
          // 成功后关闭对话框并触发刷新
          dialogVisible.value = false
          emit('submit')
        } catch (error) {
          console.error('❌ [用户编辑] 提交失败:', error)
          // 失败时不关闭对话框，让用户可以修改后重试
        } finally {
          loading.value = false
        }
      } else {
        console.warn('⚠️ [用户编辑] 表单验证失败')
      }
    })
  }
</script>
