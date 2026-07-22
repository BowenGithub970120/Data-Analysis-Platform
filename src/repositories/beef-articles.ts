/**
 * Beef Articles Repository — 牛肉行情文章领域数据访问层
 * 封装 @/api/beef/beef-cattle 调用，解耦 Store 与 API 直连
 */
import { fetchBeefArticles } from '@/api/beef/beef-cattle'
import type { BeefArticle } from '@/api/beef/beef-cattle'

export type { BeefArticle }

export interface ArticleFetchParams {
  page?: number
  pageSize?: number
  keyword?: string
  source?: string
  category?: string
  product_type?: string
  date_from?: string
  date_to?: string
}

export class BeefArticlesRepository {
  async fetchArticles(params: ArticleFetchParams): Promise<{ list: BeefArticle[]; total: number }> {
    return await fetchBeefArticles(params)
  }
}

let _instance: BeefArticlesRepository | null = null
export const useBeefArticlesRepository = () => {
  if (!_instance) _instance = new BeefArticlesRepository()
  return _instance
}
