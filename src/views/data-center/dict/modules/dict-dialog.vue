<template>
  <ElDialog
    v-model="dialog.visible"
    :title="isEdit ? '编辑字典' : '新增字典'"
    width="60%"
    align-center
    destroy-on-close
    @close="handleClose"
  >
    <ArtForm
      ref="formRef"
      v-model="form.data"
      :items="form.items"
      :rules="form.rules"
      :span="12"
      :gutter="20"
      label-width="100px"
      :show-reset="false"
      :show-submit="false"
    >
      <template #color>
        <el-color-picker
          v-model="form.data.color"
          :predefine="[
            'var(--art-success)',
            'var(--art-warning)',
            '#F56C6C',
            'var(--art-gray-600)'
          ]"
        />
      </template>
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
  import { cloneDeep, isEmpty, omit } from 'lodash-es'
  import { addDict, editDict } from '@/api/other/data-center'
  import { useUserStore } from '@/store/modules/user'
  import { uniqueValidator } from '@/utils/form/validator'
  import { toRef } from 'vue'

  type DictListItem = Api.DataCenter.DictListItem

  const emits = defineEmits(['success'])

  const userStore = useUserStore()
  const getDictMap = toRef(userStore, 'getDictMap')

  const formRef = ref<HTMLFormElement>()

  const dialog = ref({
    visible: false,
    loading: false
  })

  const dataDefault = {
    typeId: '',
    dictTypeName: '',
    label: '',
    code: '',
    value: '',
    i18nScope: '1',
    status: '1',
    sort: 0,
    color: '',
    remark: ''
  }
  const form = ref({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    data: cloneDeep(dataDefault) as DictListItem | Record<string, any>,
    items: computed(
      () =>
        [
          {
            label: '所属类型',
            key: 'dictTypeName',
            type: 'input',
            span: 24,
            props: {
              placeholder: '请输入所属类型',
              clearable: true,
              disabled: true
            }
          },
          {
            label: '字典标签',
            key: 'label',
            type: 'input',
            props: {
              placeholder: '请输入字典标签',
              clearable: true
            }
          },
          {
            label: '字典编码',
            key: 'code',
            type: 'input',
            props: {
              placeholder: '请输入字典编码',
              clearable: true
            }
          },
          {
            label: '字典值',
            key: 'value',
            type: 'input',
            props: {
              placeholder: '请输入字典值',
              clearable: true
            }
          },
          {
            label: '国际化范围',
            key: 'i18nScope',
            type: 'radiogroup',
            props: {
              options: getDictMap.value.i18nScope ?? []
            }
          },
          {
            label: '状态',
            key: 'status',
            type: 'radiogroup',
            props: {
              options: getDictMap.value.status ?? []
            }
          },
          {
            label: '排序',
            key: 'sort',
            type: 'number',
            props: {
              placeholder: '请输入排序'
            }
          },
          {
            label: '文字颜色',
            key: 'color',
            slots: 'color'
          },
          {
            label: '备注信息',
            key: 'remark',
            type: 'input',
            span: 24,
            props: {
              placeholder: '请输入描述',
              type: 'textarea',
              rows: 4,
              clearable: true
            }
          }
        ] as FormItem[]
    ),
    rules: computed<FormRules>(() => {
      return {
        label: [{ required: true, message: '字典标签不能为空', trigger: 'change' }],
        code: [
          { required: true, message: '字典编码不能为空', trigger: 'change' },
          {
            validator: uniqueValidator({
              table: 'dict',
              field: 'code',
              getExcludeId: (): string | undefined => form.value.data?.id,
              message: '字典编码已存在'
            }),
            trigger: 'change'
          }
        ],
        value: [{ required: true, message: '字典值不能为空', trigger: 'change' }]
      }
    })
  })

  const handleOpen = (data: DictListItem = {} as DictListItem) => {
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
        const {
          data: { id, ...rest }
        } = form.value
        const params = omit<DictListItem>(
          {
            ...(rest as DictListItem)
          },
          ['dictTypeName']
        )
        if (!isEdit.value) {
          await addDict(params as DictListItem)
        } else {
          await editDict(id as string, params as DictListItem)
        }
        //获取新的字典列表（强制刷新缓存）
        await userStore.fetchDictList()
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

  const isEdit = computed(() => !!form.value.data?.id)
</script>

<style scoped lang="scss"></style>
