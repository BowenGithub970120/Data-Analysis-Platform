/**
 * useArticleFilters — 高级筛选状态、选项加载、徽标样式
 */
import { fetchFilterOptions } from '@/api/beef/article-sqlite'

// 来源徽标色板
const SOURCE_PALETTE: Record<string, string> = {
  USDA外国农业服务局: 'bg-sky-500/15 text-sky-300 border-sky-500/25',
  'Globo Rural（巴西）': 'bg-green-500/15 text-green-300 border-green-500/25',
  MLA澳大利亚肉类与畜牧业: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/25',
  全国畜牧总站: 'bg-orange-500/15 text-orange-300 border-orange-500/25',
  '商务部大宗农产品进口（肉类）': 'bg-red-500/15 text-red-300 border-red-500/25',
  'La Nación（阿根廷）': 'bg-blue-500/15 text-blue-300 border-blue-500/25',
  'Infobae（阿根廷）': 'bg-rose-500/15 text-rose-300 border-rose-500/25',
  'BLS（美国劳工统计局）': 'bg-slate-500/15 text-slate-300 border-slate-500/25',
  领鲜云冻品: 'bg-primary/15 text-primary border-primary/25',
  鸿鹏供应链: 'bg-violet-500/15 text-violet-300 border-violet-500/25',
  Minerva美利华: 'bg-info/15 text-info border-info/25',
  一号牧场资讯: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25',
  和一农业发展集团: 'bg-success/15 text-success border-success/25',
  玉湖百应: 'bg-warning/15 text-warning border-warning/25'
}

// 分类徽标色板
const CATEGORY_PALETTE: Record<string, string> = {
  新闻: 'bg-info/15 text-info border-info/25',
  报告: 'bg-warning/15 text-warning border-warning/25',
  研究报告: 'bg-warning/15 text-warning border-warning/25',
  数据报告: 'bg-amber-500/15 text-amber-300 border-amber-500/25',
  微信公众号: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25',
  行业资讯: 'bg-primary/15 text-primary border-primary/25',
  市场动态: 'bg-rose-500/15 text-rose-300 border-rose-500/25'
}

export function useArticleFilters() {
  // ─── 筛选面板显示 ─────────────────────────────────────────
  const showFilters = ref(false)

  // ─── 筛选表单 ────────────────────────────────────────────
  const filterForm = ref({
    years: [] as string[],
    authors: [] as string[],
    sources: [] as string[],
    categories: [] as string[]
  })

  // ─── 可用选项 ────────────────────────────────────────────
  const allYears = ref<string[]>([])
  const allAuthors = ref<string[]>([])
  const allSources = ref<string[]>([])

  // ─── 加载选项 ────────────────────────────────────────────
  const loadFilterOptions = async () => {
    try {
      const options = await fetchFilterOptions()
      allYears.value = Array.isArray(options.years) ? [...options.years] : []
      allAuthors.value = Array.isArray(options.authors) ? [...options.authors] : []
      allSources.value = Array.isArray(options.sources) ? [...options.sources] : []
    } catch (error) {
      console.error('加载筛选选项失败:', error)
    }
  }

  // ─── 重置 / 清除标签 ─────────────────────────────────────
  const resetFilters = () => {
    filterForm.value = { years: [], authors: [], sources: [], categories: [] }
  }

  const clearYears = () => {
    filterForm.value.years = []
  }
  const clearAuthors = () => {
    filterForm.value.authors = []
  }
  const clearSources = () => {
    filterForm.value.sources = []
  }
  const clearCategories = () => {
    filterForm.value.categories = []
  }

  // ─── 徽标样式工具 ─────────────────────────────────────────
  const getSourceBadgeClass = (source: string) =>
    SOURCE_PALETTE[source] ?? 'bg-white/5 text-text-secondary border-white/10'

  const getCategoryBadgeClass = (category: string) =>
    CATEGORY_PALETTE[category] ?? 'bg-white/5 text-text-secondary border-white/10'

  return {
    showFilters,
    filterForm,
    allYears,
    allAuthors,
    allSources,
    loadFilterOptions,
    resetFilters,
    clearYears,
    clearAuthors,
    clearSources,
    clearCategories,
    getSourceBadgeClass,
    getCategoryBadgeClass
  }
}
