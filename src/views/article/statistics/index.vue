<!-- 数据统计页面 - 增强版 -->
<template>
  <div class="article-statistics-page art-full-height">
    <!-- 统计卡片 -->
    <ElRow :gutter="20" class="mb-5">
      <ElCol
        v-for="(stat, index) in stats"
        :key="stat.label ?? index"
        :xs="24"
        :sm="12"
        :md="6"
        :lg="6"
      >
        <div class="art-card relative flex flex-col justify-center h-35 px-5 hover-card">
          <span class="text-g-700 text-sm">{{ stat.label }}</span>
          <ArtCountTo class="text-[26px] font-medium mt-2" :target="stat.value" :duration="1300" />
          <div class="flex-c mt-1">
            <span class="text-xs text-g-600">{{ stat.subtext }}</span>
            <ElTag
              v-if="stat.trend"
              :type="stat.trend > 0 ? 'success' : 'danger'"
              size="small"
              class="ml-2"
            >
              {{ stat.trend > 0 ? '+' : '' }}{{ stat.trend }}%
            </ElTag>
          </div>
          <div
            class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc bg-theme/10"
          >
            <ArtSvgIcon :icon="stat.icon" class="text-xl text-theme" />
          </div>
        </div>
      </ElCol>
    </ElRow>

    <!-- 图表区域 -->
    <ElRow :gutter="20" class="mb-5">
      <!-- 分类文章数量 -->
      <ElCol :xs="24" :md="12">
        <div class="art-card h-105 p-5">
          <div class="art-card-header">
            <div class="title">
              <h4>分类文章数量</h4>
              <p>各分类文章统计</p>
            </div>
          </div>
          <ArtBarChart
            v-if="categoryChartData.length > 0"
            height="calc(100% - 56px)"
            :data="categoryChartData"
            :x-axis-data="categoryLabels"
            :show-axis-line="false"
            bar-width="50%"
          />
          <div v-else class="flex-cc h-[calc(100%-56px)] text-g-600">
            <ElEmpty description="暂无分类数据" />
          </div>
        </div>
      </ElCol>

      <!-- 文章状态分布 -->
      <ElCol :xs="24" :md="12">
        <div class="art-card h-105 p-5">
          <div class="art-card-header">
            <div class="title">
              <h4>文章状态分布</h4>
              <p>草稿、已发布、已归档</p>
            </div>
          </div>
          <ArtBarChart
            height="calc(100% - 56px)"
            :data="statusChartData"
            :x-axis-data="statusLabels"
            :show-axis-line="false"
            :colors="['var(--art-gray-600)', 'var(--art-success)', 'var(--art-warning)']"
            bar-width="40%"
          />
        </div>
      </ElCol>
    </ElRow>

    <!-- 发布趋势 -->
    <ElRow :gutter="20" class="mb-5">
      <ElCol :span="24">
        <div class="art-card h-105 p-5">
          <div class="art-card-header">
            <div class="title">
              <h4>发布趋势</h4>
              <p>最近6个月文章发布趋势</p>
            </div>
          </div>
          <ArtLineChart
            v-if="publishTrendData.length > 0"
            height="calc(100% - 56px)"
            :data="publishTrendData"
            :x-axis-data="publishTrendLabels"
            :show-axis-line="false"
          />
          <div v-else class="flex-cc h-[calc(100%-56px)] text-g-600">
            <ElEmpty description="暂无发布数据" />
          </div>
        </div>
      </ElCol>
    </ElRow>

    <!-- 热门文章和最新文章 -->
    <ElRow :gutter="20" class="flex-1 min-h-0">
      <!-- 热门文章 -->
      <ElCol :xs="24" :lg="12">
        <ElCard class="art-table-card h-full" shadow="never">
          <ArtTableHeader title="热门文章 TOP 10" :loading="loading">
            <template #extra>
              <ElButton type="primary" size="small" @click="refreshData">
                <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />
                刷新
              </ElButton>
            </template>
          </ArtTableHeader>
          <ArtTable :data="topArticles" table-layout="auto" max-height="400">
            <ElTableColumn type="index" label="排名" width="80">
              <template #default="{ $index }">
                <ElTag
                  v-if="$index < 3"
                  :type="$index === 0 ? 'danger' : $index === 1 ? 'warning' : 'success'"
                  effect="dark"
                >
                  {{ $index + 1 }}
                </ElTag>
                <span v-else>{{ $index + 1 }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="title" label="标题" min-width="200" show-overflow-tooltip />
            <ElTableColumn prop="viewCount" label="浏览量" width="100" sortable>
              <template #default="{ row }">
                <ElTag type="primary">{{ row.viewCount || 0 }}</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn label="操作" width="100">
              <template #default="{ row }">
                <ElButton type="primary" size="small" text @click="handleView((row as any))">
                  <ArtSvgIcon icon="ri:eye-line" class="mr-1" />
                  查看
                </ElButton>
              </template>
            </ElTableColumn>
          </ArtTable>
        </ElCard>
      </ElCol>

      <!-- 最新文章 -->
      <ElCol :xs="24" :lg="12">
        <ElCard class="art-table-card h-full" shadow="never">
          <ArtTableHeader title="最新文章" :loading="loading"> </ArtTableHeader>
          <ArtTable :data="recentArticles" table-layout="auto" max-height="400">
            <ElTableColumn prop="title" label="标题" min-width="200" show-overflow-tooltip />
            <ElTableColumn prop="status" label="状态" width="100">
              <template #default="{ row }">
                <ElTag
                  :type="
                    row.status === 'published'
                      ? 'success'
                      : row.status === 'draft'
                        ? 'info'
                        : 'warning'
                  "
                >
                  {{ statusMap[row.status] || row.status }}
                </ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="createdAt" label="创建时间" width="180">
              <template #default="{ row }">
                {{ formatDate(row.createdAt) }}
              </template>
            </ElTableColumn>
          </ArtTable>
        </ElCard>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted } from 'vue'
  import { useRouter } from 'vue-router'
  import { ElMessage } from '@/utils/element'
  import {
    fetchArticleStatistics,
    fetchArticleCategories,
    fetchArticleList,
    type Article
  } from '@/api/beef/article-sqlite'
  import dayjs from 'dayjs'

  defineOptions({ name: 'ArticleStatistics' })

  const router = useRouter()
  const loading = ref(false)

  const statisticsData = ref({
    totalArticles: 0,
    totalViews: 0,
    totalCategories: 0,
    totalTags: 0,
    draft: 0,
    published: 0,
    archived: 0,
    categoryDistribution: [] as { category: string; count: number }[],
    hotArticles: [] as Article[],
    recentArticles: [] as Article[],
    publishTrend: [] as { month: string; count: number }[]
  })

  const topArticles = ref<Article[]>([])
  const recentArticles = ref<Article[]>([])

  // 状态映射
  const statusMap: Record<string, string> = {
    draft: '草稿',
    published: '已发布',
    archived: '已归档'
  }

  // 图表数据
  const categoryChartData = computed(() => {
    return statisticsData.value.categoryDistribution.map((item) => item.count)
  })

  const categoryLabels = computed(() => {
    return statisticsData.value.categoryDistribution.map((item) => item.category)
  })

  const statusChartData = computed(() => {
    return [
      statisticsData.value.draft,
      statisticsData.value.published,
      statisticsData.value.archived
    ]
  })

  const statusLabels = ['草稿', '已发布', '已归档']

  // 发布趋势数据
  const publishTrendData = computed(() => {
    return statisticsData.value.publishTrend.map((item) => item.count)
  })

  const publishTrendLabels = computed(() => {
    return statisticsData.value.publishTrend.map((item) => item.month)
  })

  // 统计卡片数据
  const stats = computed(() => [
    {
      label: '总文章数',
      value: statisticsData.value.totalArticles,
      subtext: '全部文章',
      icon: 'ri:article-line',
      trend: null
    },
    {
      label: '总浏览量',
      value: statisticsData.value.totalViews,
      subtext: '累计浏览',
      icon: 'ri:eye-line',
      trend: null
    },
    {
      label: '分类数',
      value: statisticsData.value.totalCategories,
      subtext: '文章分类',
      icon: 'ri:folder-line',
      trend: null
    },
    {
      label: '标签数',
      value: statisticsData.value.totalTags,
      subtext: '文章标签',
      icon: 'ri:price-tag-3-line',
      trend: null
    }
  ])

  // 格式化日期
  const formatDate = (date?: string) => {
    if (!date) return '-'
    return dayjs(date).format('YYYY-MM-DD HH:mm')
  }

  // 加载统计数据
  const loadStatistics = async () => {
    loading.value = true
    try {
      // 并行获取统计数据、分类列表、文章列表
      const [statsResult, categories, articlesResult] = await Promise.all([
        fetchArticleStatistics(),
        fetchArticleCategories(),
        fetchArticleList({ pageSize: 200 })
      ])

      const allArticles: Article[] = articlesResult?.list ?? []

      // 分类分布（用分类的 articleCount 或从文章列表统计）
      const categoryCountMap: Record<string, number> = {}
      allArticles.forEach((a) => {
        const key = a.category || '未分类'
        categoryCountMap[key] = (categoryCountMap[key] || 0) + 1
      })

      const categoryDistribution =
        Array.isArray(categories) && categories.length > 0
          ? categories
              .map((cat: { name: string; articleCount?: number; id?: string }) => ({
                category: cat.name,
                count:
                  cat.articleCount ||
                  categoryCountMap[cat.name] ||
                  (cat.id ? categoryCountMap[cat.id as string] : 0) ||
                  0
              }))
              .filter((c) => c.count > 0)
          : Object.entries(categoryCountMap).map(([category, count]) => ({ category, count }))

      // 总浏览量
      const totalViews = allArticles.reduce((sum, a) => sum + (a.viewCount || 0), 0)

      // 热门文章 TOP10（按浏览量排序）
      const hotArticles = [...allArticles]
        .filter((a) => a.status === 'published')
        .sort((a, b) => (b.viewCount || 0) - (a.viewCount || 0))
        .slice(0, 10)

      // 最新文章（按创建时间倒序）
      const latestArticles = [...allArticles]
        .sort((a, b) => new Date(b.createdAt || 0).getTime() - new Date(a.createdAt || 0).getTime())
        .slice(0, 10)

      // 发布趋势（最近6个月）
      const now = dayjs()
      const publishTrend = Array.from({ length: 6 }, (_, i) => {
        const month = now.subtract(5 - i, 'month')
        const label = month.format('YYYY-MM')
        const count = allArticles.filter((a) => {
          const t = a.publishTime || a.createdAt
          return t && dayjs(t).format('YYYY-MM') === label
        }).length
        return { month: month.format('M月'), count }
      })

      statisticsData.value = {
        totalArticles: statsResult.total || allArticles.length,
        totalViews,
        totalCategories: Array.isArray(categories) ? categories.length : 0,
        totalTags: 0,
        draft: statsResult.draft || allArticles.filter((a) => a.status === 'draft').length,
        published:
          statsResult.published || allArticles.filter((a) => a.status === 'published').length,
        archived: statsResult.archived || allArticles.filter((a) => a.status === 'archived').length,
        categoryDistribution,
        hotArticles,
        recentArticles: latestArticles,
        publishTrend
      }

      topArticles.value = hotArticles
      recentArticles.value = latestArticles
    } catch (error) {
      console.error('❌ 加载统计失败:', error)
      ElMessage.error('加载统计失败')
    } finally {
      loading.value = false
    }
  }

  // 刷新数据
  const refreshData = () => {
    loadStatistics()
  }

  // 查看文章
  const handleView = (article: Article) => {
    router.push({
      name: 'ArticleDetail',
      params: { id: article.id }
    })
  }

  onMounted(() => {
    loadStatistics()
  })
</script>

<style scoped lang="scss">
  .article-statistics-page {
    // 样式已由 art-full-height 和 art-table-card 提供

    .hover-card {
      cursor: pointer;
      transition: all 0.3s ease;

      &:hover {
        box-shadow: var(--el-box-shadow-light);
        transform: translateY(-4px);
      }
    }
  }
</style>
