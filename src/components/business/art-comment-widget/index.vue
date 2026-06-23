<!-- 评论组件 - 支持评论列表和回复功能 -->
<template>
  <div class="art-comment-widget">
    <!-- 评论表单 -->
    <ElForm v-if="props.showForm" class="mb-6" @submit.prevent="handleSubmit">
      <ElFormItem>
        <ElInput
          v-model="newComment.author"
          :placeholder="props.authorPlaceholder || '你的名称'"
          clearable
        />
      </ElFormItem>
      <ElFormItem>
        <ElInput
          v-model="newComment.content"
          type="textarea"
          :rows="4"
          :placeholder="props.contentPlaceholder || '简单说两句...'"
          clearable
        />
      </ElFormItem>
      <ElFormItem class="!mb-0">
        <div class="flex justify-end">
          <ElButton type="primary" @click="handleSubmit">
            {{ props.submitText || '发布' }}
          </ElButton>
        </div>
      </ElFormItem>
    </ElForm>

    <!-- 评论列表 -->
    <div>
      <h4 class="mb-4 text-base font-medium"> 评论 {{ localComments.length }} </h4>

      <div v-if="localComments.length === 0" class="py-8 text-center text-gray-400">
        暂无评论，来说两句吧~
      </div>

      <ul v-else>
        <ArtCommentItem
          v-for="comment in localComments"
          :key="comment.id"
          :comment="comment"
          :show-reply-form="showReplyForm"
          :author-placeholder="props.authorPlaceholder"
          :content-placeholder="props.contentPlaceholder"
          class="pb-4 mb-4 border-b border-gray-200 dark:border-gray-700 last:border-0"
          @toggle-reply="handleToggleReply"
          @add-reply="handleAddReply"
        />
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import ArtCommentItem from './widget/CommentItem.vue'
  import type {
    ArtCommentWidgetProps,
    CommentItem as CommentItemType,
    NewCommentForm
  } from './types'

  defineOptions({ name: 'ArtCommentWidget' })

  const props = withDefaults(defineProps<ArtCommentWidgetProps>(), {
    comments: () => [],
    showForm: true,
    authorPlaceholder: '你的名称',
    contentPlaceholder: '简单说两句...',
    submitText: '发布'
  })

  const emit = defineEmits<{
    /** 发布评论 */
    submit: [form: NewCommentForm]
    /** 添加回复 */
    reply: [commentId: number, author: string, content: string]
    /** 评论列表变更 */
    'update:comments': [comments: CommentItemType[]]
  }>()

  // 本地评论副本
  const localComments = ref<CommentItemType[]>([...props.comments])

  // 监听外部 comments 变化
  watch(
    () => props.comments,
    (newVal) => {
      localComments.value = [...newVal]
    },
    { deep: true }
  )

  // 新评论表单
  const newComment = ref<NewCommentForm>({
    author: '',
    content: ''
  })

  // 回复表单显示状态
  const showReplyForm = ref<number | null>(null)

  /** 提交评论 */
  const handleSubmit = () => {
    if (!newComment.value.author?.trim() || !newComment.value.content?.trim()) {
      return
    }

    const comment: CommentItemType = {
      id: Date.now(),
      author: newComment.value.author.trim(),
      content: newComment.value.content.trim(),
      timestamp: new Date().toISOString(),
      replies: []
    }

    localComments.value.push(comment)
    emit('update:comments', localComments.value)
    emit('submit', { ...newComment.value })

    newComment.value.author = ''
    newComment.value.content = ''
  }

  /** 切换回复表单显示 */
  const handleToggleReply = (commentId: number) => {
    showReplyForm.value = showReplyForm.value === commentId ? null : commentId
  }

  /** 添加回复 */
  const handleAddReply = (commentId: number, author: string, content: string) => {
    const comment = findComment(localComments.value, commentId)
    if (comment) {
      const reply: CommentItemType = {
        id: Date.now(),
        author,
        content,
        timestamp: new Date().toISOString(),
        replies: []
      }
      comment.replies.push(reply)
      showReplyForm.value = null
      emit('update:comments', localComments.value)
      emit('reply', commentId, author, content)
    }
  }

  /** 递归查找评论 */
  const findComment = (
    comments: CommentItemType[],
    commentId: number
  ): CommentItemType | undefined => {
    for (const comment of comments) {
      if (comment.id === commentId) {
        return comment
      }
      const found = findComment(comment.replies, commentId)
      if (found) {
        return found
      }
    }
    return undefined
  }
</script>
