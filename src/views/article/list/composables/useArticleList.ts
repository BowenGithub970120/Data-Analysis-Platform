/**
 * useArticleList — 文章列表数据、分页、分类映射
 */
import { ElMessage } from '@/utils/element'
import { useCommon } from '@/composables'
import { useUserStore } from '@/store/modules/user'
import { fetchArticleList, fetchArticleCategories, type Article } from '@/api/beef/article-sqlite'

interface GetArticleListOptions {
  backTop?: boolean
}

export function useArticleList() {
  const userStore = useUserStore()
  const currentUser = computed(() => userStore.getUserInfo)

  // ─── 状态 ───────────────────────────────────────────────
  const articleList = ref<Article[]>([])
  const isLoading = ref(true)
  const currentPage = ref(1)
  const pageSize = ref(40)
  const total = ref(0)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const categories = ref<any[]>([])

  // ─── 分类映射 ────────────────────────────────────────────
  const categoryMap = computed(() => {
    const map: Record<string, string> = {}
    categories.value.forEach((cat) => {
      if (cat.id) map[cat.id] = cat.name
      if (cat.code) map[cat.code] = cat.name
      if (cat.name) map[cat.name] = cat.name
    })
    return map
  })

  const getCategoryName = (article: Article): string | null => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    if ((article as any).category_name) return (article as any).category_name
    if (article.category) return categoryMap.value[article.category] || article.category
    return null
  }

  // ─── 加载分类 ────────────────────────────────────────────
  const loadCategories = async () => {
    try {
      const result = await fetchArticleCategories()
      categories.value = Array.isArray(result) ? result : []
    } catch (error) {
      console.error('加载分类列表失败:', error)
    }
  }

  // ─── 核心列表获取 ─────────────────────────────────────────
  /**
   * @param searchVal 搜索关键词
   * @param filterForm 高级筛选条件
   */
  const getArticleList = async (
    searchVal: string,
    filterForm: {
      years: string[]
      authors: string[]
      sources: string[]
      categories: string[]
    },
    { backTop = false }: GetArticleListOptions = {}
  ) => {
    isLoading.value = true
    try {
      const params: Record<string, number | string> = {
        current: currentPage.value,
        size: pageSize.value
      }
      if (searchVal) params.title = searchVal

      const result = await fetchArticleList(params)

      if (result) {
        let articles = result.list || []

        // 草稿仅创建者可见
        const currentUserName = currentUser.value.nickName || currentUser.value.userName || ''
        articles = articles.filter((article: Article) => {
          if (article.status === 'published') return true
          if (article.status === 'draft') return article.author === currentUserName
          return false
        })

        // 高级筛选
        if (filterForm.years.length > 0) {
          articles = articles.filter((a) => {
            if (!a.createdAt) return false
            const year = new Date(a.createdAt).getFullYear().toString()
            return filterForm.years.includes(year)
          })
        }
        if (filterForm.authors.length > 0) {
          articles = articles.filter((a) => filterForm.authors.includes(a.author || ''))
        }
        if (filterForm.sources.length > 0) {
          articles = articles.filter((a) => filterForm.sources.includes(a.source || ''))
        }
        if (filterForm.categories.length > 0) {
          articles = articles.filter((a) => {
            const name = getCategoryName(a)
            return name !== null && filterForm.categories.includes(name)
          })
        }

        articleList.value = articles
        total.value = result.total || articles.length
      }

      if (backTop) useCommon().scrollToTop()
    } catch (error) {
      console.error('获取文章列表失败:', error)
      ElMessage.error('获取文章列表失败')
    } finally {
      isLoading.value = false
    }
  }

  const handleCurrentChange = (
    val: number,
    searchVal: string,
    filterForm: Parameters<typeof getArticleList>[1]
  ) => {
    currentPage.value = val
    getArticleList(searchVal, filterForm, { backTop: true })
  }

  return {
    // 状态
    articleList,
    isLoading,
    currentPage,
    pageSize,
    total,
    categories,
    // 计算
    categoryMap,
    // 方法
    getCategoryName,
    loadCategories,
    getArticleList,
    handleCurrentChange
  }
}
