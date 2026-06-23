<!-- 评论项组件 -->
<template>
  <li>
    <div>
      <div class="flex items-center">
        <div
          class="size-8 mr-3 text-sm font-medium text-white rounded-full flex-cc"
          :style="{ background: avatarColor }"
        >
          {{ commentData.author.substring(0, 1) }}
        </div>
        <strong class="text-sm font-medium">{{ commentData.author }}</strong>
      </div>
      <p class="mt-3 text-sm text-gray-600 dark:text-gray-400">{{ commentData.content }}</p>
      <div class="flex items-center mt-2">
        <span class="text-xs text-gray-400">{{ formatDate(commentData.timestamp) }}</span>
        <span
          class="ml-4 text-xs text-gray-400 cursor-pointer hover:text-primary transition-colors"
          @click="handleToggleReply"
        >
          回复
        </span>
      </div>
    </div>

    <!-- 子评论 -->
    <ul
      v-if="commentData.replies.length > 0"
      class="pl-4 mt-3 border-l-2 border-gray-200 dark:border-gray-700"
    >
      <ArtCommentItem
        v-for="reply in commentData.replies"
        :key="reply.id"
        :comment="reply"
        :show-reply-form="showReplyForm"
        :author-placeholder="authorPlaceholder"
        :content-placeholder="contentPlaceholder"
        @toggle-reply="handleChildToggle"
        @add-reply="(commentId, author, content) => emit('addReply', commentId, author, content)"
      />
    </ul>

    <!-- 回复表单 -->
    <ElForm v-if="showReplyForm === commentData.id" class="mt-4" @submit.prevent="handleSubmit">
      <ElFormItem>
        <ElInput v-model="replyAuthor" :placeholder="authorPlaceholder" />
      </ElFormItem>
      <ElFormItem>
        <ElInput
          v-model="replyContent"
          type="textarea"
          :rows="3"
          :placeholder="contentPlaceholder"
        />
      </ElFormItem>
      <ElFormItem class="!mb-0">
        <div class="flex justify-end gap-2">
          <ElButton size="small" @click="emit('toggleReply', commentData.id)">取消</ElButton>
          <ElButton type="primary" size="small" @click="handleSubmit">发布</ElButton>
        </div>
      </ElFormItem>
    </ElForm>
  </li>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import type { CommentItem } from '../types'

  defineOptions({ name: 'ArtCommentItem' })

  const props = defineProps<{
    comment: CommentItem
    showReplyForm: number | null
    authorPlaceholder?: string
    contentPlaceholder?: string
  }>()

  const emit = defineEmits<{
    toggleReply: [commentId: number]
    addReply: [commentId: number, author: string, content: string]
  }>()

  // 使用别名避免与组件名冲突
  const commentData = computed(() => props.comment)

  const replyAuthor = ref('')
  const replyContent = ref('')

  // 预设颜色池
  const colorPool = [
    '#378add',
    'var(--art-success)',
    'var(--art-warning)',
    'var(--chart-4)',
    'var(--art-error)',
    'var(--chart-6)',
    'var(--chart-7)'
  ]

  // 根据作者名生成固定颜色
  const avatarColor = computed(() => {
    let hash = 0
    for (let i = 0; i < commentData.value.author.length; i++) {
      hash = commentData.value.author.charCodeAt(i) + ((hash << 5) - hash)
    }
    return colorPool[Math.abs(hash) % colorPool.length]
  })

  const handleToggleReply = () => {
    emit('toggleReply', commentData.value.id)
  }

  const handleChildToggle = (commentId: number) => {
    emit('toggleReply', commentId)
  }

  const handleSubmit = () => {
    if (!replyAuthor.value.trim() || !replyContent.value.trim()) {
      return
    }
    emit('addReply', commentData.value.id, replyAuthor.value.trim(), replyContent.value.trim())
    replyAuthor.value = ''
    replyContent.value = ''
  }

  const formatDate = (timestamp: string) => {
    const date = new Date(timestamp)
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  }
</script>
