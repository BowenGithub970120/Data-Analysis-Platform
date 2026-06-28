<template>
  <ElDialog
    v-model="visible"
    :title="dialogTitle"
    width="700px"
    align-center
    class="el-dialog-border"
    @close="handleClose"
  >
    <div class="button-permission-container">
      <ElAlert title="提示" type="info" :closable="false" show-icon class="mb-4">
        <template #default>
          为角色
          <strong>{{ roleSummary }}</strong> 配置按钮权限，保存后会直接更新数据库中的角色按钮权限
        </template>
      </ElAlert>

      <div class="permission-toolbar">
        <ElButton text @click="expandAllModules">全部展开</ElButton>
        <ElButton text @click="collapseAllModules">全部折叠</ElButton>
      </div>

      <ElScrollbar v-loading="loading" height="60vh">
        <div class="permission-list">
          <div v-for="module in buttonModules" :key="module.key" class="permission-module">
            <div class="module-header">
              <ElCheckbox
                v-model="module.checked"
                :indeterminate="module.indeterminate"
                @change="handleModuleCheckChange(module)"
              >
                <span class="module-title">{{ module.label }}</span>
              </ElCheckbox>
              <ElButton text class="module-collapse-btn" @click="toggleModuleCollapse(module)">
                <i :class="module.collapsed ? 'ri-arrow-down-s-line' : 'ri-arrow-up-s-line'"></i>
                <span>{{ module.collapsed ? '展开' : '折叠' }}</span>
              </ElButton>
            </div>
            <div v-show="!module.collapsed" class="sub-modules">
              <div v-for="subModule in module.subModules" :key="subModule.key" class="sub-module">
                <div class="sub-module-header">
                  <ElCheckbox
                    v-model="subModule.checked"
                    :indeterminate="subModule.indeterminate"
                    @change="handleSubModuleCheckChange(module, subModule)"
                  >
                    <span class="sub-module-title">{{ subModule.label }}</span>
                  </ElCheckbox>
                </div>
                <div class="module-buttons">
                  <ElCheckbox
                    v-for="button in subModule.buttons"
                    :key="button.key"
                    v-model="button.checked"
                    :disabled="isOperationButtonDisabled(button)"
                    class="button-checkbox"
                    @change="handleButtonCheckChange(module, subModule)"
                  >
                    <div class="button-item">
                      <ArtSvgIcon :icon="button.icon" class="button-icon" />
                      <span>{{ button.label }}</span>
                    </div>
                  </ElCheckbox>
                </div>
              </div>
            </div>
          </div>
        </div>
      </ElScrollbar>
    </div>

    <template #footer>
      <ElButton @click="handleClose">取消</ElButton>
      <ElButton @click="handleSelectAll">全选</ElButton>
      <ElButton @click="handleClearAll">清空</ElButton>
      <ElButton type="primary" :loading="loading" @click="savePermission">保存</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ElMessage } from '@/utils/element'
  import { saveRoleButtonPermissions, getRoleButtonPermissions } from '@/api/system/system-manage'
  import { getUnifiedButtonPermissionModules } from '@/config/modules/button-permissions'

  type RoleListItem = Api.SystemManage.RoleListItem

  interface ButtonItem {
    key: string
    label: string
    icon: string
    checked: boolean
  }

  interface SubModule {
    key: string
    label: string
    checked: boolean
    indeterminate: boolean
    buttons: ButtonItem[]
  }

  interface ButtonModule {
    key: string
    label: string
    checked: boolean
    indeterminate: boolean
    collapsed: boolean
    subModules: SubModule[]
  }

  interface Props {
    modelValue: boolean
    roleData?: RoleListItem
  }

  interface Emits {
    (e: 'update:modelValue', value: boolean): void
    (e: 'success'): void
  }

  const props = withDefaults(defineProps<Props>(), {
    modelValue: false,
    roleData: undefined
  })

  const emit = defineEmits<Emits>()

  const loading = ref<boolean>(false)

  // 按钮权限模块配置（二级菜单结构）
  const buttonModules = ref<ButtonModule[]>(
    getUnifiedButtonPermissionModules().map((module) => ({
      key: module.key,
      label: module.label,
      checked: false,
      indeterminate: false,
      collapsed: false,
      subModules: module.groups.map((group) => ({
        key: group.key,
        label: group.label,
        checked: false,
        indeterminate: false,
        buttons: group.buttons.map((button) => ({ ...button, checked: false }))
      }))
    }))
  )

  /**
   * 弹窗显示状态双向绑定
   */
  const visible = computed({
    get: () => props.modelValue,
    set: (value) => emit('update:modelValue', value)
  })

  const roleSummary = computed(() => {
    const roleCode = props.roleData?.roleCode?.trim()
    const roleName = props.roleData?.roleName?.trim()
    if (roleCode && roleName) return `${roleCode} · ${roleName}`
    return roleCode || roleName || '未命名角色'
  })

  const dialogTitle = computed(() => `按钮权限配置 · ${roleSummary.value}`)

  /**
   * 监听弹窗打开，加载角色的按钮权限
   */
  watch(
    () => props.modelValue,
    async (newVal) => {
      if (newVal && props.roleData) {
        await loadRoleButtonPermissions()
      }
    }
  )

  /**
   * 判断是否为"操作列"按钮
   */
  const isOperationButton = (button: ButtonItem): boolean => {
    return button.key.endsWith(':operation')
  }

  /**
   * 判断"操作列"按钮是否应该禁用
   * 所有用户都可以编辑"操作列"按钮
   */
  const isOperationButtonDisabled = (button: ButtonItem): boolean => {
    // 所有按钮都可以编辑，不禁用
    return false
  }

  /**
   * 加载角色的按钮权限
   */
  const loadRoleButtonPermissions = async () => {
    try {
      loading.value = true
      const { data } = await getRoleButtonPermissions({ roleId: props.roleData?.id })

      if (data && Array.isArray(data)) {
        // 根据返回的权限数据设置勾选状态
        buttonModules.value.forEach((module) => {
          module.subModules.forEach((subModule) => {
            subModule.buttons.forEach((button) => {
              button.checked = data.includes(button.key)
            })
            updateSubModuleCheckState(subModule)
          })
          updateModuleCheckState(module)
        })
      }
    } catch (error) {
      console.error('加载按钮权限失败:', error)
    } finally {
      loading.value = false
    }
  }

  /**
   * 更新子模块的勾选状态
   */
  const updateSubModuleCheckState = (subModule: SubModule) => {
    const checkedCount = subModule.buttons.filter((b) => b.checked).length
    const totalCount = subModule.buttons.length

    subModule.checked = checkedCount === totalCount
    subModule.indeterminate = checkedCount > 0 && checkedCount < totalCount
  }

  /**
   * 更新模块的勾选状态
   */
  const updateModuleCheckState = (module: ButtonModule) => {
    let totalButtons = 0
    let checkedButtons = 0

    module.subModules.forEach((subModule) => {
      totalButtons += subModule.buttons.length
      checkedButtons += subModule.buttons.filter((b) => b.checked).length
    })

    module.checked = checkedButtons === totalButtons && totalButtons > 0
    module.indeterminate = checkedButtons > 0 && checkedButtons < totalButtons
  }

  /**
   * 模块勾选状态变化
   */
  const handleModuleCheckChange = (module: ButtonModule) => {
    module.subModules.forEach((subModule) => {
      subModule.checked = module.checked
      subModule.indeterminate = false
      subModule.buttons.forEach((button) => {
        button.checked = module.checked
      })
    })
    module.indeterminate = false
  }

  /**
   * 子模块勾选状态变化
   */
  const handleSubModuleCheckChange = (module: ButtonModule, subModule: SubModule) => {
    subModule.buttons.forEach((button) => {
      button.checked = subModule.checked
    })
    subModule.indeterminate = false
    updateModuleCheckState(module)
  }

  /**
   * 按钮勾选状态变化
   */
  const handleButtonCheckChange = (module: ButtonModule, subModule: SubModule) => {
    updateSubModuleCheckState(subModule)
    updateModuleCheckState(module)
  }

  const toggleModuleCollapse = (module: ButtonModule) => {
    module.collapsed = !module.collapsed
  }

  const expandAllModules = () => {
    buttonModules.value.forEach((module) => {
      module.collapsed = false
    })
  }

  const collapseAllModules = () => {
    buttonModules.value.forEach((module) => {
      module.collapsed = true
    })
  }

  /**
   * 全选
   */
  const handleSelectAll = () => {
    buttonModules.value.forEach((module) => {
      module.checked = true
      module.indeterminate = false
      module.subModules.forEach((subModule) => {
        subModule.checked = true
        subModule.indeterminate = false
        subModule.buttons.forEach((button) => {
          button.checked = true
        })
      })
    })
  }

  /**
   * 清空
   */
  const handleClearAll = () => {
    buttonModules.value.forEach((module) => {
      module.checked = false
      module.indeterminate = false
      module.subModules.forEach((subModule) => {
        subModule.checked = false
        subModule.indeterminate = false
        subModule.buttons.forEach((button) => {
          button.checked = false
        })
      })
    })
  }
  const handleClose = () => {
    visible.value = false
  }

  /**
   * 保存按钮权限
   */
  const savePermission = async () => {
    try {
      loading.value = true

      // 收集所有勾选的按钮权限
      const selectedButtons: string[] = []
      buttonModules.value.forEach((module) => {
        module.subModules.forEach((subModule) => {
          subModule.buttons.forEach((button) => {
            if (button.checked) {
              selectedButtons.push(button.key)
            }
          })
        })
      })

      const params = {
        roleId: props.roleData?.id,
        buttonPermissions: selectedButtons
      }

      const { error } = await saveRoleButtonPermissions(params)

      if (!error) {
        ElMessage.success('按钮权限保存成功')
        emit('success')
        handleClose()
      }
    } catch (error) {
      console.error('保存按钮权限失败:', error)
      ElMessage.error('保存失败')
    } finally {
      loading.value = false
    }
  }
</script>

<style scoped lang="scss">
  .button-permission-container {
    .permission-toolbar {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      margin-bottom: 12px;
    }

    .permission-list {
      .permission-module {
        padding: 16px;
        margin-bottom: 24px;
        background: var(--el-fill-color-lighter);
        border-radius: 8px;

        &:last-child {
          margin-bottom: 0;
        }

        .module-header {
          display: flex;
          gap: 12px;
          align-items: center;
          justify-content: space-between;
          padding-bottom: 12px;
          margin-bottom: 16px;
          border-bottom: 2px solid var(--el-border-color);

          .module-title {
            font-size: 16px;
            font-weight: 700;
            color: var(--el-text-color-primary);
          }

          .module-collapse-btn {
            flex-shrink: 0;

            :deep(span) {
              display: inline-flex;
              gap: 4px;
              align-items: center;
            }
          }
        }

        .sub-modules {
          .sub-module {
            padding: 12px;
            margin-bottom: 16px;
            background: var(--el-bg-color);
            border-radius: 6px;

            &:last-child {
              margin-bottom: 0;
            }

            .sub-module-header {
              padding-bottom: 8px;
              margin-bottom: 10px;
              border-bottom: 1px solid var(--el-border-color-lighter);

              .sub-module-title {
                font-size: 14px;
                font-weight: 600;
                color: var(--el-text-color-regular);
              }
            }

            .module-buttons {
              display: grid;
              grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
              gap: 10px;

              .button-checkbox {
                margin: 0;

                .button-item {
                  display: flex;
                  gap: 6px;
                  align-items: center;

                  .button-icon {
                    font-size: 16px;
                    color: var(--el-color-primary);
                  }
                }
              }
            }
          }
        }
      }
    }
  }
</style>
