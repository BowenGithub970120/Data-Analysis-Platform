<!-- 内容管理页面 - 合并分类和标签管理 -->
<template>
  <div class="content-management-page art-full-height">
    <ElTabs v-model="activeTab" class="art-tabs">
      <!-- 分类管理标签页 -->
      <ElTabPane label="分类管理" name="category">
        <ElCard class="art-table-card" shadow="never">
          <!-- 表格头部 -->
          <ArtTableHeader :loading="categoryLoading" @refresh="loadCategories">
            <template #left>
              <ElSpace wrap>
                <AuthButton
                  v-ripple
                  type="primary"
                  perm="article:category:add"
                  @click="handleAddCategory"
                >
                  新增分类
                </AuthButton>
              </ElSpace>
            </template>
          </ArtTableHeader>

          <!-- 分类表格 -->
          <ArtTable
            :data="categories"
            :loading="categoryLoading"
            :columns="categoryColumns"
            table-layout="auto"
          >
          </ArtTable>
        </ElCard>
      </ElTabPane>

      <!-- 标签管理标签页 -->
      <ElTabPane label="标签管理" name="tags">
        <ElCard class="art-table-card" shadow="never">
          <!-- 表格头部 -->
          <ArtTableHeader :loading="tagLoading" @refresh="loadTags">
            <template #left>
              <ElSpace wrap>
                <AuthButton v-ripple type="primary" perm="article:tag:add" @click="handleAddTag">
                  新增标签
                </AuthButton>
              </ElSpace>
            </template>
          </ArtTableHeader>

          <!-- 标签表格 -->
          <ArtTable :data="tags" :loading="tagLoading" :columns="tagColumns" table-layout="auto">
          </ArtTable>
        </ElCard>
      </ElTabPane>
    </ElTabs>

    <!-- 分类对话框 -->
    <ArticleCategoryDialog
      v-model:visible="categoryDialogVisible"
      :title="categoryDialogTitle"
      :editing-category="currentCategory"
      @success="loadCategories"
    />

    <!-- 标签对话框 -->
    <ArticleTagDialog
      v-model:visible="tagDialogVisible"
      :title="tagDialogTitle"
      :editing-tag="currentTag"
      @success="loadTags"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted, h } from 'vue'
  import { ElMessage, ElMessageBox, ElTag } from 'element-plus'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import {
    fetchArticleCategories,
    deleteCategory,
    fetchArticleTags,
    deleteTag,
    type ArticleCategory,
    type ArticleTag
  } from '@/api/beef/article-sqlite'
  import ArticleCategoryDialog from './modules/ArticleCategoryDialog.vue'
  import ArticleTagDialog from './modules/ArticleTagDialog.vue'
  import dayjs from 'dayjs'
  import type { ColumnOption } from '@/types'

  defineOptions({ name: 'ContentManagement' })

  const activeTab = ref('category')

  // 分类相关
  const categoryLoading = ref(false)
  const categories = ref<ArticleCategory[]>([])

  // 分类表格列配置
  const categoryColumns: ColumnOption[] = [
    { type: 'index', width: 60, label: '序号', align: 'center' },
    { prop: 'name', label: '分类名称', minWidth: 150 },
    { prop: 'code', label: '分类编码', width: 150 },
    { prop: 'sort', label: '排序', width: 100, align: 'center' },
    {
      prop: 'articleCount',
      label: '文章数量',
      width: 120,
      align: 'center',
      formatter: (row: ArticleCategory) => {
        const count =
          (row as unknown as Record<string, unknown>).articleCount ||
          (row as unknown as Record<string, unknown>).article_count ||
          0
        return h(ElTag, { type: 'primary' }, () => count)
      }
    },
    {
      prop: 'createdAt',
      label: '创建时间',
      width: 180,
      formatter: (row: ArticleCategory) => {
        const date =
          (row as unknown as Record<string, unknown>).createdAt ||
          (row as unknown as Record<string, unknown>).created_at ||
          (row as unknown as Record<string, unknown>).createTime ||
          (row as unknown as Record<string, unknown>).create_time
        return formatDate(date as string | undefined)
      }
    },
    {
      prop: 'operation',
      label: '操作',
      width: 150,
      fixed: 'right',
      formatter: (row: ArticleCategory) => {
        return h('div', { class: 'flex gap-2' }, [
          h(ArtButtonTable, {
            type: 'edit',
            permission: 'article:category:edit',
            onClick: () => handleEditCategory(row)
          }),
          h(ArtButtonTable, {
            type: 'delete',
            permission: 'article:category:delete',
            onClick: () => handleDeleteCategory(row)
          })
        ])
      }
    }
  ]
  const categoryDialogVisible = ref(false)
  const categoryDialogTitle = ref('新增分类')
  const currentCategory = ref<ArticleCategory | null>(null)

  // 标签相关
  const tagLoading = ref(false)
  const tags = ref<ArticleTag[]>([])

  // 标签表格列配置
  const tagColumns: ColumnOption[] = [
    { type: 'index', width: 60, label: '序号', align: 'center' },
    {
      prop: 'name',
      label: '标签名称',
      minWidth: 150,
      formatter: (row: ArticleTag) => {
        return h(
          ElTag,
          {
            color: row.color || 'var(--art-primary)',
            effect: 'dark',
            size: 'default'
          },
          () => row.name
        )
      }
    },
    { prop: 'color', label: '标签颜色', width: 120, align: 'center' },
    {
      prop: 'articleCount',
      label: '文章数量',
      width: 120,
      align: 'center',
      formatter: (row: ArticleTag) => {
        const count =
          (row as unknown as Record<string, unknown>).articleCount ||
          (row as unknown as Record<string, unknown>).article_count ||
          0
        return h(ElTag, { type: 'primary' }, () => count)
      }
    },
    {
      prop: 'createdAt',
      label: '创建时间',
      width: 180,
      formatter: (row: ArticleTag) => {
        const date =
          (row as unknown as Record<string, unknown>).createdAt ||
          (row as unknown as Record<string, unknown>).created_at ||
          (row as unknown as Record<string, unknown>).createTime ||
          (row as unknown as Record<string, unknown>).create_time
        return formatDate(date as string | undefined)
      }
    },
    {
      prop: 'operation',
      label: '操作',
      width: 150,
      align: 'center',
      fixed: 'right',
      formatter: (row: ArticleTag) => {
        return h('div', { class: 'flex gap-2 justify-center' }, [
          h(ArtButtonTable, {
            type: 'edit',
            permission: 'article:tag:edit',
            onClick: () => handleEditTag(row)
          }),
          h(ArtButtonTable, {
            type: 'delete',
            permission: 'article:tag:delete',
            onClick: () => handleDeleteTag(row)
          })
        ])
      }
    }
  ]

  const tagDialogVisible = ref(false)
  const tagDialogTitle = ref('新增标签')
  const currentTag = ref<ArticleTag | null>(null)

  // 格式化日期
  const formatDate = (date?: string) => {
    if (!date) return '-'
    return dayjs(date).format('YYYY-MM-DD HH:mm')
  }

  // ==================== 分类管理 ====================

  // 加载分类列表
  const loadCategories = async () => {
    categoryLoading.value = true
    try {
      const result = await fetchArticleCategories()

      categories.value = Array.isArray(result) ? result : []
    } catch (error) {
      console.error('❌ 加载分类失败:', error)
      ElMessage.error('加载分类失败')
    } finally {
      categoryLoading.value = false
    }
  }

  // 新增分类
  const handleAddCategory = () => {
    categoryDialogTitle.value = '新增分类'
    currentCategory.value = null
    categoryDialogVisible.value = true
  }

  // 编辑分类
  const handleEditCategory = (category: ArticleCategory) => {
    categoryDialogTitle.value = '编辑分类'
    currentCategory.value = category
    categoryDialogVisible.value = true
  }

  // 删除分类
  const handleDeleteCategory = async (category: ArticleCategory) => {
    try {
      await ElMessageBox.confirm(`确定要删除分类"${category.name}"吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      await deleteCategory(category.id!)
      ElMessage.success('删除成功')
      await loadCategories()
    } catch (_error) {
      // 用户取消
    }
  }

  // ==================== 标签管理 ====================

  // 加载标签列表
  const loadTags = async () => {
    tagLoading.value = true
    try {
      const result = await fetchArticleTags()

      tags.value = Array.isArray(result) ? result : []
    } catch (error) {
      console.error('❌ 加载标签失败:', error)
      ElMessage.error('加载标签失败')
    } finally {
      tagLoading.value = false
    }
  }

  // 新增标签
  const handleAddTag = () => {
    tagDialogTitle.value = '新增标签'
    currentTag.value = null
    tagDialogVisible.value = true
  }

  // 编辑标签
  const handleEditTag = (tag: ArticleTag) => {
    tagDialogTitle.value = '编辑标签'
    currentTag.value = tag
    tagDialogVisible.value = true
  }

  // 删除标签
  const handleDeleteTag = async (tag: ArticleTag) => {
    try {
      await ElMessageBox.confirm(`确定要删除标签"${tag.name}"吗？`, '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      await deleteTag(tag.id!)
      ElMessage.success('删除成功')
      await loadTags()
    } catch (_error) {
      // 用户取消
    }
  }

  onMounted(() => {
    loadCategories()
    loadTags()
  })
</script>

<style scoped lang="scss">
  .content-management-page {
    padding: 20px;

    .art-tabs {
      :deep(.el-tabs__header) {
        margin-bottom: 20px;
      }
    }
  }
</style>
