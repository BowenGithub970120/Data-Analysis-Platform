<!-- 文章编辑对话框 -->
<template>
  <ElDialog
    v-model="dialog.visible"
    :title="isEdit ? '编辑文章' : '新增文章'"
    width="80%"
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
  import { ElMessage } from '@/utils/element'
  import { createArticle, updateArticle, type Article } from '@/api/beef/article-sqlite'
  import { useUserStore } from '@/store/modules/user'

  const emits = defineEmits(['success'])

  const formRef = ref<HTMLFormElement>()

  const dialog = ref({
    visible: false,
    loading: false
  })

  const dataDefault: Partial<Article> = {
    title: '',
    content: '',
    summary: '',
    cover: '',
    category: '',
    tags: [],
    status: 'draft'
  }

  const form = ref({
    data: cloneDeep(dataDefault) as Partial<Article>,
    items: [
      {
        label: '文章标题',
        key: 'title',
        type: 'input',
        span: 24,
        props: {
          placeholder: '请输入文章标题',
          clearable: true
        }
      },
      {
        label: '文章摘要',
        key: 'summary',
        type: 'input',
        span: 24,
        props: {
          placeholder: '请输入文章摘要',
          type: 'textarea',
          rows: 3,
          clearable: true
        }
      },
      {
        label: '封面图片',
        key: 'cover',
        type: 'input',
        span: 24,
        props: {
          placeholder: '请输入封面图片URL',
          clearable: true
        }
      },
      {
        label: '分类',
        key: 'category',
        type: 'input',
        props: {
          placeholder: '请输入分类',
          clearable: true
        }
      },
      {
        label: '标签',
        key: 'tags',
        type: 'input',
        props: {
          placeholder: '请输入标签，多个用逗号分隔',
          clearable: true
        }
      },
      {
        label: '状态',
        key: 'status',
        type: 'select',
        props: {
          placeholder: '请选择状态',
          options: [
            { label: '草稿', value: 'draft' },
            { label: '已发布', value: 'published' },
            { label: '已归档', value: 'archived' }
          ]
        }
      },
      {
        label: '文章内容',
        key: 'content',
        type: 'input',
        span: 24,
        props: {
          placeholder: '请输入文章内容（支持 Markdown）',
          type: 'textarea',
          rows: 10,
          clearable: true
        }
      }
    ] as FormItem[],
    rules: {
      title: [{ required: true, message: '文章标题不能为空', trigger: 'change' }],
      content: [{ required: true, message: '文章内容不能为空', trigger: 'change' }]
    } as FormRules
  })

  const handleOpen = (data: Partial<Article> = {}) => {
    dialog.value = {
      ...unref(dialog),
      visible: true
    }
    if (!isEmpty(data)) {
      form.value.data = {
        ...form.value.data,
        ...data,
        tags: Array.isArray(data.tags) ? data.tags : []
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

        // 处理标签：如果是字符串，转换为数组
        const tags = Array.isArray(data.tags)
          ? data.tags
          : typeof (data.tags as unknown) === 'string'
            ? String(data.tags)
                .split(',')
                .map((t: string) => t.trim())
                .filter(Boolean)
            : []

        const params: Omit<Article, 'id'> = {
          title: data.title || '',
          content: data.content,
          summary: data.summary,
          cover: data.cover,
          category: data.category,
          tags,
          status: data.status,
          author: data.author,
          authorId: data.authorId,
          source: data.source,
          year: data.year,
          viewCount: data.viewCount,
          likeCount: data.likeCount,
          createdAt: data.createdAt,
          updatedAt: data.updatedAt,
          deletedAt: data.deletedAt,
          publishTime: data.publishTime,
          category_name: data.category_name
        }

        if (!isEdit.value) {
          // 创建文章时传入当前用户信息
          await createArticle(params)
          ElMessage.success('创建成功')
        } else {
          await updateArticle(data.id!, params)
          ElMessage.success('更新成功')
        }
        emits('success')
        handleClose()
      } finally {
        dialog.value.loading = false
      }
    } catch (error) {}
  }

  defineExpose({
    handleOpen
  })

  const isEdit = computed(() => !!form.value.data?.id)
</script>

<style scoped lang="scss"></style>
