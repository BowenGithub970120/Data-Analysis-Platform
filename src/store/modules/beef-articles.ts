/**
 * beef-articles store
 * 管理牛肉行情文章列表状态
 */
import { defineStore } from 'pinia'
import { ref, reactive, computed } from 'vue'
import type { BeefArticle } from '@/repositories/beef-articles'
import { useBeefArticlesRepository } from '@/repositories/beef-articles'

export interface ArticleFilters {
  keyword: string
  source: string
  category: string
  product_type: string
  date_from: string
  date_to: string
  sort_by: string
  order: 'asc' | 'desc'
  page: number
  page_size: number
}

export const useArticlesStore = defineStore('beef-articles', () => {
  const repo = useBeefArticlesRepository()
  const articles = ref<BeefArticle[]>([])
  const total = ref(0)
  const loading = ref(false)

  const filters = reactive<ArticleFilters>({
    keyword: '',
    source: '',
    category: '',
    product_type: '',
    date_from: '',
    date_to: '',
    sort_by: 'publish_time',
    order: 'desc',
    page: 1,
    page_size: 20
  })

  // currentPage/pageSize 直接映射到 filters，避免双份状态不同步
  const currentPage = computed({
    get: () => filters.page,
    set: (v: number) => {
      filters.page = v
    }
  })
  const pageSize = computed({
    get: () => filters.page_size,
    set: (v: number) => {
      filters.page_size = v
    }
  })

  async function fetchArticles() {
    loading.value = true
    try {
      const res = await repo.fetchArticles({
        page: filters.page,
        pageSize: filters.page_size,
        keyword: filters.keyword || undefined,
        source: filters.source || undefined,
        category: filters.category || undefined,
        date_from: filters.date_from || undefined,
        date_to: filters.date_to || undefined
      })
      articles.value = res.list
      total.value = res.total
    } catch (e) {
      console.error('[beef-articles] fetchArticles error:', e)
      articles.value = []
      total.value = 0
    } finally {
      loading.value = false
    }
  }

  function setArticles(list: BeefArticle[], count: number) {
    articles.value = list
    total.value = count
  }

  function setLoading(val: boolean) {
    loading.value = val
  }

  function setPage(page: number) {
    filters.page = page
  }

  function setPageSize(size: number) {
    filters.page_size = size
  }

  function reset() {
    articles.value = []
    total.value = 0
    loading.value = false
    filters.keyword = ''
    filters.source = ''
    filters.category = ''
    filters.product_type = ''
    filters.date_from = ''
    filters.date_to = ''
    filters.sort_by = 'publish_time'
    filters.order = 'desc'
    filters.page = 1
    filters.page_size = 20
  }

  // list 是 articles 的别名，兼容部分页面直接使用 store.list
  const list = articles

  return {
    articles,
    list,
    total,
    loading,
    currentPage,
    pageSize,
    filters,
    fetchArticles,
    setArticles,
    setLoading,
    setPage,
    setPageSize,
    reset
  }
})
