/**
 * useArticleActions — 新增/编辑/删除/状态切换/批量导出 PDF
 */
import { getCssVar } from '@/utils/ui/colors'
import { ElMessage, ElMessageBox } from '@/utils/element'
import DOMPurify from 'dompurify'
import { router } from '@/router'
import {
  deleteArticle,
  updateArticle,
  fetchArticleDetail,
  type Article
} from '@/api/beef/article-sqlite'

// 状态常量
const STATUS_LABEL: Record<string, string> = {
  published: '已发布',
  draft: '草稿',
  archived: '已归档'
}
const STATUS_TYPE: Record<string, string> = {
  published: 'success',
  draft: 'warning',
  archived: 'info'
}

export function useArticleActions(
  /** 外部依赖：用于批量导出时获取分类名 */
  getCategoryName: (article: Article) => string | null,
  /** 刷新列表回调 */
  onRefresh: () => Promise<void>
) {
  const exportingBatch = ref(false)
  const selectedArticles = ref<Article[]>([])

  // ─── PDF 依赖懒加载 ───────────────────────────────────────
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let pdfDepsPromise: Promise<any[]> | null = null
  const preloadPdfDeps = () => {
    if (!pdfDepsPromise) {
      pdfDepsPromise = Promise.all([import('html2canvas'), import('jspdf')])
    }
    return pdfDepsPromise
  }

  // ─── 状态工具 ────────────────────────────────────────────
  const statusLabel = (s: string) => STATUS_LABEL[s] ?? s ?? '-'
  const statusTagType = (s: string): 'info' | 'success' | 'primary' | 'warning' | 'danger' =>
    (STATUS_TYPE[s] ?? 'info') as 'info' | 'success' | 'primary' | 'warning' | 'danger'

  // ─── 路由跳转 ────────────────────────────────────────────
  const toDetail = (item: Article) => {
    router.push({ name: 'ArticleDetail', params: { id: item.id } })
  }

  const toEdit = (item: Article) => {
    router.push({ name: 'ArticlePublish', query: { id: item.id } })
  }

  const toAddArticle = () => {
    router.push({ name: 'ArticlePublish' })
  }

  // ─── 行点击 ──────────────────────────────────────────────
  const handleRowClick = (
    row: Article,
    column: { type?: string; property?: string; label?: string }
  ) => {
    if (column.type === 'selection' || column.property === 'actions' || column.label === '操作')
      return
    toDetail(row)
  }

  // ─── 选择变化 ────────────────────────────────────────────
  const handleSelectionChange = (selection: Article[]) => {
    selectedArticles.value = selection
  }

  // ─── 状态切换 ────────────────────────────────────────────
  const handleStatusChange = async (item: Article, newStatus: string) => {
    if (item.status === newStatus) return
    try {
      await updateArticle(item.id!, { status: newStatus as Article['status'] })
      item.status = newStatus as Article['status']
      ElMessage.success('状态已更新')
    } catch (error) {
      console.error('更新状态失败:', error)
      ElMessage.error('更新状态失败')
    }
  }

  // ─── 删除 ────────────────────────────────────────────────
  const handleDelete = async (item: Article) => {
    try {
      await ElMessageBox.confirm(
        `确定要删除文章"${item.title}"吗？删除后将移至回收站。`,
        '删除确认',
        { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
      )
      await deleteArticle(item.id!)
      ElMessage.success('文章已移至回收站')
      await onRefresh()
    } catch (error) {
      if (error !== 'cancel') {
        console.error('删除文章失败:', error)
      }
    }
  }

  // ─── 批量导出 PDF ─────────────────────────────────────────
  const handleBatchExportPDF = async () => {
    if (selectedArticles.value.length === 0) {
      ElMessage.warning('请先选择要导出的文章')
      return
    }

    try {
      await ElMessageBox.confirm(
        `确定要导出选中的 ${selectedArticles.value.length} 篇文章为PDF吗？这可能需要一些时间。`,
        '批量导出确认',
        { confirmButtonText: '确定', cancelButtonText: '取消', type: 'info' }
      )

      exportingBatch.value = true
      ElMessage.info('正在批量生成PDF，请稍候...')

      const JSZip = (await import('jszip')).default
      const zip = new JSZip()
      let successCount = 0
      let failCount = 0

      const [{ default: html2canvas }, { default: jsPDF }] = await preloadPdfDeps()

      for (let i = 0; i < selectedArticles.value.length; i++) {
        const article = selectedArticles.value[i]
        try {
          ElMessage.info(`正在处理 ${i + 1}/${selectedArticles.value.length}: ${article.title}`)

          const articleDetail = await fetchArticleDetail(article.id!)
          if (!articleDetail) {
            failCount++
            continue
          }

          const tempContainer = document.createElement('div')
          tempContainer.style.cssText =
            'position:absolute;left:-9999px;width:800px;background:#fff;padding:40px;'

          const categoryName = getCategoryName(article)
          const summaryHtml = articleDetail.summary
            ? `<div style="padding:16px;background:#f5f7fa;border-left:4px solid #409eff;margin-bottom:20px;">
                 <div style="font-weight:bold;margin-bottom:8px;">文章摘要</div>
                 <div>${articleDetail.summary.replace(/<[^>]*>/g, '')}</div>
               </div>`
            : ''

          const safeTitle = DOMPurify.sanitize(articleDetail.title || '', { ALLOWED_TAGS: [] })
          const safeAuthor = DOMPurify.sanitize(articleDetail.author || '匿名作者', {
            ALLOWED_TAGS: []
          })
          const safeContent = DOMPurify.sanitize(articleDetail.content || '')
          const safeCategory = categoryName
            ? DOMPurify.sanitize(categoryName, { ALLOWED_TAGS: [] })
            : ''

          tempContainer.innerHTML = `
            <div style="font-family:var(--font-sans);">
              <h1 style="font-size:28px;margin-bottom:20px;color:#303133;">${safeTitle}</h1>
              <div style="display:flex;gap:16px;margin-bottom:20px;font-size:14px;color:#606266;">
                <span>👤 ${safeAuthor}</span>
                <span>📅 ${new Date(articleDetail.publishTime || articleDetail.createdAt || Date.now()).toLocaleDateString('zh-CN')}</span>
                <span>👁 ${articleDetail.viewCount || 0} 阅读</span>
                ${safeCategory ? `<span>📁 ${safeCategory}</span>` : ''}
              </div>
              ${summaryHtml}
              <div style="line-height:1.8;color:#303133;">${safeContent}</div>
            </div>`

          document.body.appendChild(tempContainer)
          const canvas = await html2canvas(tempContainer, {
            scale: 2,
            useCORS: true,
            logging: false,
            backgroundColor: getCssVar('--default-box-color') || '#ffffff'
          })
          document.body.removeChild(tempContainer)

          const imgWidth = 210
          const pageHeight = 297
          const imgHeight = (canvas.height * imgWidth) / canvas.width
          let heightLeft = imgHeight
          const pdf = new jsPDF('p', 'mm', 'a4')
          const imgData = canvas.toDataURL('image/jpeg', 1.0)
          pdf.addImage(imgData, 'JPEG', 0, 0, imgWidth, imgHeight)
          heightLeft -= pageHeight
          while (heightLeft > 0) {
            const position = heightLeft - imgHeight
            pdf.addPage()
            pdf.addImage(imgData, 'JPEG', 0, position, imgWidth, imgHeight)
            heightLeft -= pageHeight
          }

          const pdfBlob = pdf.output('blob')
          zip.file(`${article.title.replace(/[\\/:*?"<>|]/g, '_')}.pdf`, pdfBlob)
          successCount++
        } catch (error) {
          console.error(`导出文章 ${article.title} 失败:`, error)
          failCount++
        }
      }

      const zipBlob = await zip.generateAsync({ type: 'blob' })
      const link = document.createElement('a')
      link.href = URL.createObjectURL(zipBlob)
      link.download = `文章批量导出_${Date.now()}.zip`
      link.click()
      URL.revokeObjectURL(link.href)

      ElMessage.success(`批量导出完成！成功: ${successCount} 篇，失败: ${failCount} 篇`)
      selectedArticles.value = []
    } catch (error) {
      if (error !== 'cancel') {
        console.error('批量导出失败:', error)
        ElMessage.error('批量导出失败')
      }
    } finally {
      exportingBatch.value = false
    }
  }

  return {
    exportingBatch,
    selectedArticles,
    preloadPdfDeps,
    statusLabel,
    statusTagType,
    toDetail,
    toEdit,
    toAddArticle,
    handleRowClick,
    handleSelectionChange,
    handleStatusChange,
    handleDelete,
    handleBatchExportPDF
  }
}
