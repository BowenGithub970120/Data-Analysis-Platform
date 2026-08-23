<!-- 回收站页面 -->
<template>
  <div class="recycle-bin-page art-full-height">
    <!-- 统计卡片 -->
    <ElRow :gutter="20" class="mb-5">
      <ElCol :xs="24" :sm="12" :md="6" :lg="6">
        <div class="art-card relative flex flex-col justify-center h-35 px-5">
          <span class="text-g-700 text-sm">回收站文章</span>
          <ArtCountTo
            class="text-[26px] font-medium mt-2"
            :target="articles.length"
            :duration="1300"
          />
          <div class="flex-c mt-1">
            <span class="text-xs text-g-600">待处理</span>
          </div>
          <div
            class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc bg-theme/10"
          >
            <ArtSvgIcon icon="ri:delete-bin-line" class="text-xl text-theme" />
          </div>
        </div>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="6" :lg="6">
        <div class="art-card relative flex flex-col justify-center h-35 px-5">
          <span class="text-g-700 text-sm">即将过期</span>
          <ArtCountTo
            class="text-[26px] font-medium mt-2"
            :target="expiringSoonCount"
            :duration="1300"
          />
          <div class="flex-c mt-1">
            <span class="text-xs text-g-600">7天内</span>
          </div>
          <div
            class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc"
            style="background: rgb(245 108 108 / 10%)"
          >
            <ArtSvgIcon
              icon="ri:alarm-warning-line"
              class="text-xl"
              :style="{ color: 'var(--el-color-danger)' }"
            />
          </div>
        </div>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="6" :lg="6">
        <div class="art-card relative flex flex-col justify-center h-35 px-5">
          <span class="text-g-700 text-sm">今日删除</span>
          <ArtCountTo
            class="text-[26px] font-medium mt-2"
            :target="todayDeletedCount"
            :duration="1300"
          />
          <div class="flex-c mt-1">
            <span class="text-xs text-g-600">新增</span>
          </div>
          <div
            class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc"
            style="background: rgb(230 162 60 / 10%)"
          >
            <ArtSvgIcon
              icon="ri:calendar-line"
              class="text-xl"
              :style="{ color: 'var(--el-color-warning)' }"
            />
          </div>
        </div>
      </ElCol>
      <ElCol :xs="24" :sm="12" :md="6" :lg="6">
        <div class="art-card relative flex flex-col justify-center h-35 px-5">
          <span class="text-g-700 text-sm">自动清理</span>
          <div class="text-[26px] font-medium mt-2">30天</div>
          <div class="flex-c mt-1">
            <span class="text-xs text-g-600">保留期限</span>
          </div>
          <div
            class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc"
            style="background: rgb(103 194 58 / 10%)"
          >
            <ArtSvgIcon
              icon="ri:time-line"
              class="text-xl"
              :style="{ color: 'var(--el-color-success)' }"
            />
          </div>
        </div>
      </ElCol>
    </ElRow>

    <!-- 回收站列表 -->
    <ElCard class="art-table-card" shadow="never">
      <!-- 表格头部 -->
      <ArtTableHeader :loading="loading" @refresh="handleRefresh">
        <template #left>
          <ElSpace wrap>
            <ElButton
              v-ripple
              v-auth="'article:recycle:clear'"
              type="danger"
              :disabled="articles.length === 0"
              @click="handleClearAll"
            >
              清空回收站
            </ElButton>
          </ElSpace>
        </template>
      </ArtTableHeader>

      <!-- 提示信息 -->
      <ElAlert
        v-if="articles.length > 0"
        title="回收站中的文章将在 30 天后自动永久删除"
        type="info"
        :closable="false"
        show-icon
        class="tip-alert"
      />

      <!-- 文章表格 -->
      <ArtTable :data="articles" :loading="loading" :columns="columns" table-layout="auto">
      </ArtTable>

      <!-- 空状态 -->
      <ElEmpty v-if="articles.length === 0 && !loading" description="回收站为空" :image-size="120">
        <ElButton type="primary" @click="$router.push('/article/list')"> 返回文章列表 </ElButton>
      </ElEmpty>
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, h } from 'vue'
  import { ElMessage, ElMessageBox, ElTag } from 'element-plus'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import {
    fetchRecycleBin,
    restoreArticle,
    permanentlyDeleteArticle,
    clearRecycleBin,
    type Article
  } from '@/api/beef/article-sqlite'
  import dayjs from 'dayjs'
  import type { ColumnOption } from '@/types'

  defineOptions({ name: 'ArticleRecycle' })

  const loading = ref(false)
  const articles = ref<Article[]>([])
  const pagination = ref({
    current: 1,
    size: 10,
    total: 0
  })

  // 表格列配置
  const columns: ColumnOption[] = [
    { type: 'globalIndex', width: 60, label: '序号' },
    {
      prop: 'title',
      label: '文章标题',
      minWidth: 200,
      showOverflowTooltip: true,
      formatter: (row: Article) => {
        return h('div', { class: 'title-cell' }, [
          h('span', row.title),
          isExpiringSoon(row.deletedAt ?? undefined)
            ? h(ElTag, { type: 'danger', size: 'small' }, () => '即将过期')
            : null
        ])
      }
    },
    { prop: 'category', label: '分类', width: 120 },
    {
      prop: 'tags',
      label: '标签',
      width: 180,
      formatter: (row: Article) => {
        if (row.tags && row.tags.length > 0) {
          return h('div', { class: 'tags-cell' }, [
            ...row.tags
              .slice(0, 2)
              .map((tag: string) => h(ElTag, { size: 'small', class: 'mr-1' }, () => tag)),
            row.tags.length > 2
              ? h('span', { class: 'more-tags' }, `+${row.tags.length - 2}`)
              : null
          ])
        }
        return h('span', { class: 'text-gray' }, '无标签')
      }
    },
    {
      prop: 'deletedAt',
      label: '删除时间',
      width: 180,
      formatter: (row: Article) => formatDate(row.deletedAt ?? undefined)
    },
    {
      prop: 'daysLeft',
      label: '剩余天数',
      width: 120,
      formatter: (row: Article) => {
        const days = getDaysLeft(row.deletedAt ?? undefined)
        const type = getDaysLeftType(row.deletedAt ?? undefined)
        return h(ElTag, { type }, () => `${days} 天`)
      }
    },
    {
      prop: 'operation',
      label: '操作',
      width: 200,
      fixed: 'right',
      formatter: (row: Article) => {
        return h('div', { class: 'flex gap-2' }, [
          h(ArtButtonTable, {
            icon: 'ri:arrow-go-back-line',
            permission: 'article:recycle:restore',
            text: '恢复',
            onClick: () => handleRestore(row)
          }),
          h(ArtButtonTable, {
            type: 'delete',
            icon: 'ri:delete-bin-line',
            permission: 'article:recycle:delete',
            text: '永久删除',
            onClick: () => handleDeletePermanently(row)
          })
        ])
      }
    }
  ]

  // 即将过期数量（7天内）
  const expiringSoonCount = computed(() => {
    return articles.value.filter((article) => {
      const days = getDaysLeft(article.deletedAt)
      return days <= 7 && days > 0
    }).length
  })

  // 今日删除数量
  const todayDeletedCount = computed(() => {
    return articles.value.filter((article) => {
      if (!article.deletedAt) return false
      const deleteDate = dayjs(article.deletedAt)
      const today = dayjs().startOf('day')
      return deleteDate.isAfter(today)
    }).length
  })

  // 格式化日期
  const formatDate = (date?: string) => {
    if (!date) return '-'
    return dayjs(date).format('YYYY-MM-DD HH:mm')
  }

  // 计算剩余天数
  const getDaysLeft = (deletedAt?: string | null) => {
    if (!deletedAt) return 0
    const deleteDate = dayjs(deletedAt)
    const expireDate = deleteDate.add(30, 'day')
    const now = dayjs()
    const daysLeft = expireDate.diff(now, 'day')
    return Math.max(0, daysLeft)
  }

  // 获取剩余天数标签类型
  const getDaysLeftType = (deletedAt?: string) => {
    const days = getDaysLeft(deletedAt)
    if (days <= 3) return 'danger'
    if (days <= 7) return 'warning'
    return 'success'
  }

  // 是否即将过期
  const isExpiringSoon = (deletedAt?: string) => {
    return getDaysLeft(deletedAt) <= 7
  }

  // 加载回收站列表
  const loadRecycleBin = async () => {
    loading.value = true
    try {
      const result = await fetchRecycleBin()

      const list = result.list ?? (Array.isArray(result) ? result : [])
      articles.value = list.map((item: Article) => ({
        ...item,
        deletedAt: item.deletedAt,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        trashId: (item as any).trashId || item.id // 优先使用后端返回的 trashId 字段
      }))
      pagination.value.total = result.total ?? articles.value.length
    } catch (error) {
      console.error('❌ 加载回收站失败:', error)
      ElMessage.error('加载回收站失败')
    } finally {
      loading.value = false
    }
  }

  // 恢复文章
  const handleRestore = async (article: Article) => {
    try {
      await ElMessageBox.confirm(`确定要恢复文章"${article.title}"吗？`, '恢复确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'success'
      })

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await restoreArticle((article as any).trashId ?? article.id)
      ElMessage.success('恢复成功')
      loadRecycleBin()
    } catch (_error) {
      // 用户取消
    }
  }

  // 永久删除
  const handleDeletePermanently = async (article: Article) => {
    try {
      await ElMessageBox.confirm(
        `确定要永久删除文章"${article.title}"吗？此操作不可恢复！`,
        '永久删除确认',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'error'
        }
      )

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await permanentlyDeleteArticle((article as any).trashId ?? article.id ?? '')
      ElMessage.success('已永久删除')
      loadRecycleBin()
    } catch (_error) {
      // 用户取消
    }
  }

  // 清空回收站
  const handleClearAll = async () => {
    try {
      await ElMessageBox.confirm(
        '确定要清空回收站吗？所有文章将被永久删除，此操作不可恢复！',
        '清空回收站确认',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'error'
        }
      )

      await clearRecycleBin()
      ElMessage.success('回收站已清空')
      loadRecycleBin()
    } catch (_error) {
      // 用户取消
    }
  }

  // 刷新
  const handleRefresh = () => {
    loadRecycleBin()
    ElMessage.success('刷新成功')
  }

  onMounted(() => {
    loadRecycleBin()
  })
</script>

<style scoped lang="scss">
  .recycle-bin-page {
    .title-cell {
      display: flex;
      gap: 10px;
      align-items: center;

      span {
        flex: 1;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }

    .tags-cell {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;

      .more-tags {
        font-size: 12px;
        color: #999;
      }
    }

    .text-gray {
      color: #999;
    }
  }
</style>
