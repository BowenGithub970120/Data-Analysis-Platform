<template>
  <div class="comments-section">
    <ElDivider />
    <div class="comments-header">
      <h3 class="comments-title">
        <ArtSvgIcon icon="ri:chat-3-line" class="mr-2" />
        文章留言 ({{ comments.length }})
      </h3>
    </div>

    <div class="comment-input-area">
      <ElInput
        v-model="commentContent"
        type="textarea"
        :rows="4"
        placeholder="写下你的留言..."
        maxlength="500"
        show-word-limit
        :disabled="submitting"
      />
      <div class="comment-actions">
        <ElCheckbox v-model="isAnonymous" :disabled="submitting">匿名留言</ElCheckbox>
        <ElButton
          type="primary"
          :loading="submitting"
          :disabled="!commentContent.trim()"
          @click="handleSubmit"
        >
          <ArtSvgIcon icon="ri:send-plane-line" class="mr-1" />
          发布留言
        </ElButton>
      </div>
    </div>

    <div v-loading="loading" class="comments-list">
      <div v-if="comments.length === 0" class="no-comments">
        <ElEmpty description="暂无留言，快来抢沙发吧~" :image-size="100" />
      </div>
      <div v-else class="comment-items">
        <div v-for="comment in comments" :key="comment.id" class="comment-item">
          <div class="comment-avatar">
            <ElAvatar :size="40">
              <ArtSvgIcon :icon="comment.isAnonymous ? 'ri:user-forbid-line' : 'ri:user-3-fill'" />
            </ElAvatar>
          </div>
          <div class="comment-content-wrapper">
            <div class="comment-header">
              <span class="comment-author">
                {{ comment.authorName }}
                <ElTag v-if="comment.isAnonymous" type="info" size="small" class="ml-2">匿名</ElTag>
              </span>
              <span class="comment-time">{{ formatTime(comment.createdAt || '') }}</span>
            </div>
            <div class="comment-content">{{ comment.content }}</div>
            <div class="comment-actions">
              <ElButton
                v-if="canDelete(comment)"
                type="danger"
                link
                size="small"
                @click="comment.id && $emit('delete', comment.id)"
              >
                <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
                删除
              </ElButton>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref } from 'vue'
  import type { ArticleComment } from '@/api/article'

  defineProps<{
    comments: ArticleComment[]
    loading: boolean
    submitting: boolean
    canDelete: (comment: ArticleComment) => boolean
    formatTime: (date: string) => string
  }>()

  const emit = defineEmits<{
    (e: 'submit', content: string, isAnonymous: boolean): void
    (e: 'delete', commentId: string): void
  }>()

  const commentContent = ref('')
  const isAnonymous = ref(false)

  function handleSubmit() {
    if (!commentContent.value.trim()) return
    emit('submit', commentContent.value, isAnonymous.value)
    commentContent.value = ''
    isAnonymous.value = false
  }
</script>
