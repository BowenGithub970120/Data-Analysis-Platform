<!-- 文章详情页面 -->
<template>
  <!-- eslint-disable vue/no-v-html -->
  <div class="article-detail-page">
    <ElCard v-loading="loading" shadow="never" class="detail-card">
      <!-- 头部操作栏 -->
      <template #header>
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <ElButton circle @click="handleBack">
              <template #icon>
                <ElIcon><Back /></ElIcon>
              </template>
            </ElButton>
            <span class="header-title">文章详情</span>
          </div>
          <div class="flex items-center gap-2">
            <ElButton v-if="canEdit" v-auth="'article:edit'" type="primary" @click="handleEdit">
              <ArtSvgIcon icon="ri:edit-line" class="mr-1" />
              编辑
            </ElButton>
            <AuthButton
              perm="article:detail:export-pdf"
              :loading="exporting"
              @click="handleExportPDF"
            >
              <ArtSvgIcon icon="ri:file-pdf-line" class="mr-1" />
              导出PDF
            </AuthButton>
          </div>
        </div>
      </template>

      <!-- 文章内容 -->
      <div v-if="article.id" class="article-content">
        <!-- 文章标题 -->
        <h1 class="article-title">{{ article.title }}</h1>

        <!-- 文章元信息 -->
        <div class="article-meta">
          <div class="meta-item">
            <ArtSvgIcon icon="ri:user-line" class="meta-icon" />
            <span>{{ article.author || '匿名' }}</span>
          </div>
          <div class="meta-item">
            <ArtSvgIcon icon="ri:calendar-line" class="meta-icon" />
            <span>{{ formatDate(article.publishTime || article.createdAt) }}</span>
          </div>
          <div class="meta-item">
            <ArtSvgIcon icon="ri:eye-line" class="meta-icon" />
            <span>{{ article.viewCount || 0 }} 阅读</span>
          </div>
          <div v-if="article.source" class="meta-item">
            <ArtSvgIcon icon="ri:links-line" class="meta-icon" />
            <span>{{ article.source }}</span>
          </div>
          <div v-if="categoryName" class="meta-item">
            <ArtSvgIcon icon="ri:folder-line" class="meta-icon" />
            <ElTag size="small" type="primary">{{ categoryName }}</ElTag>
          </div>
          <div class="meta-item">
            <ElTag :type="article.status === 'published' ? 'success' : 'info'" size="small">
              {{ article.status === 'published' ? '已发布' : '草稿' }}
            </ElTag>
          </div>
        </div>

        <!-- 文章摘要 -->
        <div v-if="article.summary" class="article-summary">
          <div class="summary-title">
            <ArtSvgIcon icon="ri:file-text-line" />
            <span>文章摘要</span>
          </div>
          <div class="summary-content" v-html="sanitizedSummary"></div>
        </div>

        <ElDivider />

        <!-- 文章正文 -->
        <div class="article-body" v-html="sanitizedContent"></div>

        <!-- 文章底部信息 -->
        <div class="article-footer">
          <ElDivider />
          <div class="footer-info">
            <div class="info-item">
              <span class="label">创建时间：</span>
              <span>{{ formatDateTime(article.createdAt) }}</span>
            </div>
            <div v-if="article.updatedAt" class="info-item">
              <span class="label">最后更新：</span>
              <span>{{ formatDateTime(article.updatedAt) }}</span>
            </div>
          </div>
        </div>

        <ArticleComments
          :comments="comments"
          :loading="loadingComments"
          :submitting="submittingComment"
          :can-delete="canDeleteComment"
          :format-time="formatCommentTime"
          @submit="handleSubmitComment"
          @delete="(id) => handleDeleteComment(id)"
        />
      </div>

      <!-- 空状态 -->
      <ElEmpty v-else description="文章不存在或已被删除" />
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, onMounted, computed } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { Back } from '@element-plus/icons-vue'
  import { useDateFormat } from '@vueuse/core'
  import DOMPurify from 'dompurify'
  import {
    fetchArticleDetail,
    fetchArticleCategories,
    fetchArticleComments,
    createComment,
    deleteComment,
    type ArticleComment
  } from '@/api/beef/article-sqlite'
  import { useUserStore } from '@/store/modules/user'
  import AuthButton from '@/components/AuthButton.vue'
  import ArticleComments from './components/ArticleComments.vue'

  defineOptions({ name: 'ArticleDetail' })

  const route = useRoute()
  const router = useRouter()
  const userStore = useUserStore()

  const loading = ref(false)
  const exporting = ref(false)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const article = ref<any>({})
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const categories = ref<any[]>([])

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let pdfDepsPromise: Promise<any[]> | null = null
  const preloadPdfDeps = () => {
    if (!pdfDepsPromise) {
      pdfDepsPromise = Promise.all([import('html2canvas'), import('jspdf')])
    }
    return pdfDepsPromise
  }

  // 留言相关
  const comments = ref<ArticleComment[]>([])
  const commentContent = ref('')
  const submittingComment = ref(false)
  const loadingComments = ref(false)
  const isAnonymous = ref(false) // 是否匿名留言

  // 当前用户
  const currentUser = computed(() => userStore.getUserInfo)

  // 获取当前用户显示名（优先 nickName，其次 userName）
  const currentUserName = computed(() => {
    return (
      currentUser.value.userName ||
      currentUser.value.nickName ||
      currentUser.value.email?.split('@')[0] ||
      ''
    )
  })

  // XSS 防护：使用 DOMPurify 净化后端返回的 HTML 内容
  const sanitizedSummary = computed(() =>
    article.value.summary ? DOMPurify.sanitize(article.value.summary) : ''
  )
  const sanitizedContent = computed(() =>
    article.value.content ? DOMPurify.sanitize(article.value.content) : ''
  )

  // 是否可以编辑：作者本人，或文章为匿名（author 为空）且当前用户已登录
  const canEdit = computed(() => {
    if (!currentUserName.value) return false
    // 匿名文章（author 为空）：任何登录用户都可以编辑（或按需改为管理员才能编辑）
    if (!article.value.author) return true
    return article.value.author === currentUserName.value
  })

  // 是否可以删除留言（只有留言作者本人或文章作者可以删除）
  const canDeleteComment = (comment: ArticleComment) => {
    if (!currentUserName.value) return false
    // 匿名留言：只有文章作者可以删除
    if (comment.isAnonymous) {
      return !!article.value.author && article.value.author === currentUserName.value
    }
    // 实名留言：留言作者本人或文章作者可以删除
    return (
      comment.authorName === currentUserName.value || article.value.author === currentUserName.value
    )
  }

  // 获取分类名称
  const categoryName = computed(() => {
    if (!article.value.category || !categories.value.length) return ''

    const category = categories.value.find(
      (cat) =>
        cat.id === article.value.category ||
        cat.code === article.value.category ||
        cat.name === article.value.category
    )

    return category ? category.name : article.value.category
  })

  // 格式化日期（仅日期）
  const formatDate = (dateStr: string) => {
    if (!dateStr) return '-'
    return useDateFormat(dateStr, 'YYYY年MM月DD日').value
  }

  // 格式化日期时间（完整）
  const formatDateTime = (dateStr: string) => {
    if (!dateStr) return '-'
    return useDateFormat(dateStr, 'YYYY-MM-DD HH:mm:ss').value
  }

  // 格式化留言时间（相对时间）
  const formatCommentTime = (dateStr: string) => {
    if (!dateStr) return '-'

    const now = new Date().getTime()
    const time = new Date(dateStr).getTime()
    const diff = now - time

    const minute = 60 * 1000
    const hour = 60 * minute
    const day = 24 * hour

    if (diff < minute) {
      return '刚刚'
    } else if (diff < hour) {
      return `${Math.floor(diff / minute)} 分钟前`
    } else if (diff < day) {
      return `${Math.floor(diff / hour)} 小时前`
    } else if (diff < 7 * day) {
      return `${Math.floor(diff / day)} 天前`
    } else {
      return useDateFormat(dateStr, 'YYYY-MM-DD HH:mm').value
    }
  }

  // 加载分类列表
  const loadCategories = async () => {
    try {
      const result = await fetchArticleCategories()
      categories.value = Array.isArray(result) ? result : []
    } catch (error) {
      console.error('加载分类列表失败:', error)
    }
  }

  // 加载文章详情
  const loadArticle = async () => {
    loading.value = true
    try {
      const id = route.params.id as string
      const result = await fetchArticleDetail(id)

      if (result) {
        article.value = result
      } else {
        ElMessage.error('文章不存在')
        article.value = {}
      }
    } catch (error) {
      console.error('加载文章失败:', error)
      ElMessage.error('加载文章失败')
      article.value = {}
    } finally {
      loading.value = false
    }
  }

  // 加载留言列表
  const loadComments = async () => {
    loadingComments.value = true
    try {
      const id = route.params.id
      if (typeof id !== 'string') return
      const result = await fetchArticleComments(id)

      if (result) {
        comments.value = Array.isArray(result) ? result : []
      }
    } catch (error) {
      console.error('加载留言失败:', error)
    } finally {
      loadingComments.value = false
    }
  }

  // 提交留言
  const handleSubmitComment = async () => {
    if (!commentContent.value.trim()) {
      ElMessage.warning('请输入留言内容')
      return
    }

    submittingComment.value = true
    try {
      const id = route.params.id as string
      const authorName = isAnonymous.value ? '匿名用户' : currentUserName.value || '匿名用户'
      await createComment({
        articleId: id,
        content: commentContent.value.trim(),
        author: authorName,
        authorName: authorName,
        isAnonymous: isAnonymous.value
      })

      ElMessage.success('留言发布成功')
      // 清空输入框和匿名选项
      commentContent.value = ''
      isAnonymous.value = false

      // 重新加载留言列表
      await loadComments()
    } catch (error) {
      console.error('发布留言失败:', error)
      ElMessage.error('发布留言失败')
    } finally {
      submittingComment.value = false
    }
  }

  // 删除留言
  const handleDeleteComment = async (commentId: string) => {
    try {
      await ElMessageBox.confirm('确定要删除这条留言吗？', '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      await deleteComment(commentId)

      ElMessage.success('留言已删除')
      // 重新加载留言列表
      await loadComments()
    } catch (error) {
      if (error !== 'cancel') {
        console.error('删除留言失败:', error)
      }
    }
  }

  // 返回
  const handleBack = () => {
    router.back()
  }

  // 编辑文章
  const handleEdit = () => {
    router.push({ name: 'ArticlePublish', query: { id: article.value.id } })
  }

  // 导出PDF（不包含留言）
  const handleExportPDF = async () => {
    if (!article.value.id) {
      ElMessage.warning('文章不存在，无法导出')
      return
    }

    exporting.value = true
    ElMessage.info('正在生成PDF，请稍候...')

    try {
      const [{ default: html2canvas }, { default: jsPDF }] = await preloadPdfDeps()

      // 创建临时容器
      const tempContainer = document.createElement('div')
      tempContainer.style.position = 'absolute'
      tempContainer.style.left = '-9999px'
      tempContainer.style.width = '800px'
      tempContainer.style.background = '#ffffff'
      tempContainer.style.padding = '40px'

      // 构建文章HTML内容（不包含留言）
      // XSS 防护：所有来自后端的 HTML 字段均通过 DOMPurify 净化
      const safeTitle = DOMPurify.sanitize(article.value.title || '', { ALLOWED_TAGS: [] })
      const safeAuthor = DOMPurify.sanitize(article.value.author || '匿名作者', {
        ALLOWED_TAGS: []
      })
      const safeSummaryText = article.value.summary
        ? DOMPurify.sanitize(article.value.summary, { ALLOWED_TAGS: [] })
        : ''
      const safeContent = DOMPurify.sanitize(article.value.content || '')

      tempContainer.innerHTML = `
      <div style="font-family: var(--font-sans);">
        <h1 style="font-size: 28px; margin-bottom: 20px; color: #303133;">${safeTitle}</h1>
        <div style="display: flex; gap: 16px; margin-bottom: 20px; font-size: 14px; color: #606266;">
          <span>👤 ${safeAuthor}</span>
          <span>📅 ${formatDate(article.value.publishTime || article.value.createdAt)}</span>
          <span>👁 ${article.value.viewCount || 0} 阅读</span>
          ${categoryName.value ? `<span>📁 ${DOMPurify.sanitize(categoryName.value, { ALLOWED_TAGS: [] })}</span>` : ''}
        </div>
        ${
          safeSummaryText
            ? `
          <div style="padding: 16px; background: #f5f7fa; border-left: 4px solid #409eff; margin-bottom: 20px;">
            <div style="font-weight: bold; margin-bottom: 8px;">文章摘要</div>
            <div>${safeSummaryText}</div>
          </div>
        `
            : ''
        }
        <div style="line-height: 1.8; color: #303133;">
          ${safeContent}
        </div>
      </div>
    `

      document.body.appendChild(tempContainer)

      // 使用 html2canvas 转换为图片
      const canvas = await html2canvas(tempContainer, {
        scale: 2,
        useCORS: true,
        logging: false,
        backgroundColor: getCssVar('--default-box-color') || '#ffffff'
      })

      // 移除临时容器
      document.body.removeChild(tempContainer)

      // 创建 PDF
      const imgWidth = 210
      const pageHeight = 297
      const imgHeight = (canvas.height * imgWidth) / canvas.width
      let heightLeft = imgHeight

      const pdf = new jsPDF('p', 'mm', 'a4')
      let position = 0

      const imgData = canvas.toDataURL('image/jpeg', 1.0)
      pdf.addImage(imgData, 'JPEG', 0, position, imgWidth, imgHeight)
      heightLeft -= pageHeight

      while (heightLeft > 0) {
        position = heightLeft - imgHeight
        pdf.addPage()
        pdf.addImage(imgData, 'JPEG', 0, position, imgWidth, imgHeight)
        heightLeft -= pageHeight
      }

      // 下载PDF
      pdf.save(`${article.value.title}.pdf`)
      ElMessage.success('PDF导出成功')
    } catch (error) {
      console.error('导出PDF失败:', error)
      ElMessage.error('导出PDF失败')
    } finally {
      exporting.value = false
    }
  }

  onMounted(async () => {
    preloadPdfDeps()
    await loadCategories()
    await loadArticle()
    await loadComments()
  })
</script>

<style scoped lang="scss">
  .article-detail-page {
    max-width: 1200px;
    padding: 20px;
    margin: 0 auto;

    .detail-card {
      overflow: hidden;
      border-radius: 12px;

      :deep(.el-card__header) {
        padding: 20px 24px;
        color: var(--el-text-color-primary);
        background: var(--art-main-bg-color);
        border-bottom: 1px solid var(--el-border-color-light);

        .header-title {
          font-size: 18px;
          font-weight: 600;
          color: var(--el-text-color-primary);
        }

        .el-button {
          &.is-circle {
            color: var(--el-text-color-regular);
            background: var(--el-fill-color);
            border: 1px solid var(--el-border-color);

            &:hover {
              color: var(--el-color-primary);
              background: var(--el-fill-color-light);
              border-color: var(--el-color-primary);
            }
          }

          &:not(.is-circle) {
            font-weight: 600;

            &:hover {
              box-shadow: var(--shadow-md);
              transform: translateY(-1px);
            }
          }
        }
      }

      :deep(.el-card__body) {
        padding: 40px;
        background: var(--el-bg-color);
      }
    }

    .article-content {
      .article-title {
        margin-bottom: 24px;
        font-size: 32px;
        font-weight: 700;
        line-height: 1.4;
        color: var(--el-text-color-primary);
      }

      .article-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 20px;
        padding: 16px;
        margin-bottom: 24px;
        background: var(--el-fill-color-light);
        border: 1px solid var(--el-border-color-lighter);
        border-radius: 8px;

        .meta-item {
          display: flex;
          gap: 6px;
          align-items: center;
          font-size: 14px;
          color: var(--el-text-color-regular);

          .meta-icon {
            font-size: 16px;
            color: var(--el-text-color-secondary);
          }
        }
      }

      .article-summary {
        padding: 20px;
        margin-bottom: 24px;
        background: var(--el-color-primary-light-9);
        border-left: 4px solid var(--el-color-primary);
        border-radius: 8px;

        .summary-title {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 12px;
          font-size: 16px;
          font-weight: 600;
          color: var(--el-color-primary);

          svg {
            font-size: 20px;
          }
        }

        .summary-content {
          font-size: 15px;
          line-height: 1.8;
          color: var(--el-text-color-regular);

          :deep(p) {
            margin: 0;
          }
        }
      }

      .article-body {
        margin-top: 32px;
        font-size: 16px;
        line-height: 1.9;
        color: var(--el-text-color-primary);

        :deep(p) {
          margin-bottom: 16px;
          text-align: justify;
        }

        :deep(h1),
        :deep(h2),
        :deep(h3),
        :deep(h4),
        :deep(h5),
        :deep(h6) {
          margin-top: 24px;
          margin-bottom: 16px;
          font-weight: 600;
          color: var(--el-text-color-primary);
        }

        :deep(h1) {
          font-size: 28px;
        }

        :deep(h2) {
          font-size: 24px;
        }

        :deep(h3) {
          font-size: 20px;
        }

        :deep(img) {
          max-width: 100%;
          height: auto;
          margin: 20px 0;
          border-radius: 8px;
          box-shadow: var(--shadow-md);
        }

        :deep(blockquote) {
          padding: 16px 20px;
          margin: 20px 0;
          color: var(--el-text-color-regular);
          background: var(--el-fill-color-light);
          border-left: 4px solid var(--el-color-primary);
          border-radius: 4px;
        }

        :deep(code) {
          padding: 2px 6px;
          font-family: var(--font-mono);
          font-size: 14px;
          color: var(--el-color-danger);
          background: var(--el-fill-color);
          border-radius: 4px;
        }

        :deep(pre) {
          padding: 16px;
          margin: 20px 0;
          overflow-x: auto;
          background: var(--code-bg-color);
          border-radius: 8px;

          code {
            padding: 0;
            color: #cdd6f4;
            background: transparent;
          }
        }

        :deep(ul),
        :deep(ol) {
          padding-left: 24px;
          margin: 16px 0;

          li {
            margin-bottom: 8px;
          }
        }

        :deep(table) {
          width: 100%;
          margin: 20px 0;
          border-collapse: collapse;

          th,
          td {
            padding: 12px;
            text-align: left;
            border: 1px solid var(--el-border-color);
          }

          th {
            font-weight: 600;
            color: var(--el-text-color-primary);
            background: var(--el-fill-color-light);
          }
        }
      }

      .article-footer {
        margin-top: 40px;

        .footer-info {
          display: flex;
          flex-wrap: wrap;
          gap: 24px;
          font-size: 14px;
          color: var(--el-text-color-secondary);

          .info-item {
            .label {
              font-weight: 600;
              color: var(--el-text-color-regular);
            }
          }
        }
      }

      // 留言区域样式
      .comments-section {
        margin-top: 40px;

        .comments-header {
          margin-bottom: 24px;

          .comments-title {
            display: flex;
            align-items: center;
            margin: 0;
            font-size: 20px;
            font-weight: 600;
            color: var(--el-text-color-primary);
          }
        }

        .comment-input-area {
          padding: 20px;
          margin-bottom: 32px;
          background: var(--el-fill-color-light);
          border: 1px solid var(--el-border-color-light);
          border-radius: 12px;

          :deep(.el-textarea__inner) {
            font-size: 14px;
            line-height: 1.6;
            border-radius: 8px;

            &:focus {
              border-color: var(--el-color-primary);
            }
          }

          .comment-actions {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-top: 12px;

            :deep(.el-checkbox) {
              font-size: 14px;
              color: var(--el-text-color-regular);

              .el-checkbox__label {
                font-weight: 500;
              }
            }

            .el-button {
              padding: 10px 24px;
              font-weight: 600;
              border-radius: 8px;
              transition: all 0.3s;

              &:hover:not(:disabled) {
                box-shadow: 0 4px 12px var(--el-color-primary-light-5);
                transform: translateY(-2px);
              }
            }
          }
        }

        .comments-list {
          .no-comments {
            padding: 40px 0;
          }

          .comment-items {
            .comment-item {
              display: flex;
              gap: 16px;
              padding: 20px;
              margin-bottom: 16px;
              background: var(--el-bg-color);
              border: 1px solid var(--el-border-color-light);
              border-radius: 12px;
              transition: all 0.3s;

              &:hover {
                border-color: var(--el-border-color);
                box-shadow: var(--shadow-md);
              }

              .comment-avatar {
                flex-shrink: 0;

                :deep(.el-avatar) {
                  background: var(--el-color-primary);
                }

                // 匿名用户头像样式
                :deep(.el-avatar:has([icon*='forbid'])) {
                  background: var(--el-fill-color-dark);
                }
              }

              .comment-content-wrapper {
                flex: 1;
                min-width: 0;

                .comment-header {
                  display: flex;
                  gap: 12px;
                  align-items: center;
                  margin-bottom: 8px;

                  .comment-author {
                    display: flex;
                    gap: 8px;
                    align-items: center;
                    font-size: 15px;
                    font-weight: 600;
                    color: var(--el-text-color-primary);
                  }

                  .comment-time {
                    font-size: 13px;
                    color: var(--el-text-color-secondary);
                  }
                }

                .comment-content {
                  margin-bottom: 8px;
                  font-size: 14px;
                  line-height: 1.8;
                  color: var(--el-text-color-regular);
                  word-wrap: break-word;
                  white-space: pre-wrap;
                }

                .comment-actions {
                  display: flex;
                  gap: 8px;

                  .el-button {
                    padding: 4px 8px;
                    font-size: 13px;
                  }
                }
              }
            }
          }
        }
      }
    }
  }

  // 响应式设计
  @media (max-width: ($breakpoint-md - 1px)) {
    .article-detail-page {
      padding: 12px;

      .detail-card {
        :deep(.el-card__body) {
          padding: 20px;
        }
      }

      .article-content {
        .article-title {
          font-size: 24px;
        }

        .article-meta {
          gap: 12px;
        }

        .article-body {
          font-size: 15px;
        }

        .comments-section {
          .comment-item {
            flex-direction: column;
            gap: 12px;
          }
        }
      }
    }
  }
</style>
