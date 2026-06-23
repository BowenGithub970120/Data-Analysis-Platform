<template>
  <ElDialog
    v-model="dialog.visible"
    title="赋予角色"
    width="50%"
    align-center
    destroy-on-close
    @close="handleClose"
  >
    <ArtForm
      ref="formRef"
      v-model="form.data"
      class="pr-4"
      :items="form.items"
      :rules="form.rules"
      :span="24"
      :gutter="20"
      label-width="80px"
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
  import ArtForm, { type FormItem } from '@/components/core/forms/art-form/index.vue'
  import { cloneDeep, isEmpty } from 'lodash-es'
  import type { FormRules } from '@/utils/element'
  import { editUser, fetchGetEnableRoleList } from '@/api/system/system-manage'

  import UserListItem = Api.SystemManage.UserListItem
  import RoleListItem = Api.SystemManage.RoleListItem
  import DictListItem = Api.DataCenter.DictListItem

  const emits = defineEmits(['success'])

  const dialog = ref({
    visible: false,
    loading: false
  })

  const dataDefault = {
    roleId: undefined
  }
  const form = ref({
    data: cloneDeep(dataDefault) as { id?: string; roleId?: string },
    items: computed<FormItem[]>(() => {
      return [
        {
          label: '角色',
          key: 'roleId',
          type: 'select',
          props: {
            multiple: false,
            options: select.value?.roles ?? []
          }
        }
      ]
    }),
    rules: computed<FormRules>(() => {
      return {}
    })
  })

  const select = ref({
    roles: [] as DictListItem[]
  })

  const handleResetFields = () => {
    form.value.data = cloneDeep(dataDefault)
  }

  const handleOpen = (data: UserListItem = {} as UserListItem) => {
    dialog.value = {
      ...unref(dialog),
      visible: true
    }
    if (!isEmpty(data)) {
      const { id, roleId } = data
      form.value.data = {
        roleId: roleId ?? undefined,
        id
      }
    }
  }
  const handleClose = () => {
    handleResetFields()
    dialog.value = {
      ...unref(dialog),
      visible: false
    }
  }

  const handleSubmit = async () => {
    try {
      dialog.value.loading = true
      const { data } = form.value

      const params = {
        ...data
      }
      await editUser(params as UserListItem)
      emits('success')
      handleClose()
    } finally {
      dialog.value.loading = false
    }
  }

  const handleGetRoles = async () => {
    const { data } = await fetchGetEnableRoleList()
    select.value = {
      ...unref(select),
      roles: (data as RoleListItem[]).map(({ id, roleName }) => {
        return {
          label: roleName,
          value: id
        }
      }) as DictListItem[]
    }
  }

  onMounted(() => {
    handleGetRoles()
  })

  defineExpose({
    handleOpen
  })
</script>

<style scoped lang="scss"></style>
