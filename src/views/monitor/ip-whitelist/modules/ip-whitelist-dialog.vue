<!-- IP 白名单编辑对话框 -->
<template>
  <ElDialog
    v-model="dialog.visible"
    :title="isEdit ? '编辑 IP 白名单' : '新增 IP 白名单'"
    width="500px"
    align-center
    destroy-on-close
    @close="handleClose"
  >
    <ArtForm
      ref="formRef"
      v-model="form.data"
      :items="form.items"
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
  import { cloneDeep, isEmpty } from 'lodash-es'
  import { ipWhitelistApi, type IPWhitelistItem } from '@/api/monitor/ip-whitelist'

  const emits = defineEmits(['success'])

  const formRef = ref<HTMLFormElement>()

  const dialog = ref({
    visible: false,
    loading: false
  })

  const dataDefault: Partial<IPWhitelistItem> = {
    ip_address: '',
    description: '',
    enabled: true
  }

  const form = ref({
    data: cloneDeep(dataDefault) as Partial<IPWhitelistItem>,
    items: [
      {
        label: 'IP 地址',
        key: 'ip_address',
        type: 'input',
        props: {
          placeholder: '请输入 IP 地址，如：192.168.1.1',
          clearable: true
        }
      },
      {
        label: '描述',
        key: 'description',
        type: 'input',
        props: {
          placeholder: '请输入描述信息',
          type: 'textarea',
          rows: 3,
          clearable: true
        }
      },
      {
        label: '状态',
        key: 'enabled',
        type: 'switch',
        props: {
          activeText: '启用',
          inactiveText: '禁用'
        }
      }
    ] as FormItem[],
    rules: {
      ip_address: [
        { required: true, message: 'IP 地址不能为空', trigger: 'change' },
        {
          pattern: /^(\d{1,3}\.){3}\d{1,3}$/,
          message: '请输入正确的 IP 地址格式',
          trigger: 'change'
        }
      ]
    } as FormRules
  })

  const handleOpen = (data: Partial<IPWhitelistItem> = {}) => {
    dialog.value = {
      ...unref(dialog),
      visible: true
    }
    if (!isEmpty(data)) {
      form.value.data = {
        ...form.value.data,
        ...data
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

  const handleResetFields = () => {
    form.value.data = cloneDeep(dataDefault)
  }

  const handleSubmit = async () => {
    if (!formRef.value) return

    try {
      await formRef.value.validate()
      try {
        dialog.value.loading = true
        const { data } = form.value

        if (!isEdit.value) {
          await ipWhitelistApi.add({
            ip_address: data.ip_address || '',
            description: data.description || '',
            enabled: data.enabled ?? true
          })
          ElMessage.success('添加成功')
        } else {
          await ipWhitelistApi.update(data.id!, {
            ip_address: data.ip_address,
            description: data.description,
            enabled: data.enabled
          })
          ElMessage.success('更新成功')
        }
        emits('success')
        handleClose()
      } finally {
        dialog.value.loading = false
      }
    } catch {}
  }

  defineExpose({
    handleOpen
  })

  const isEdit = computed(() => !!form.value.data?.id)
</script>

<style scoped lang="scss"></style>
