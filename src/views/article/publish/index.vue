<!-- 文章发布页面 -->
<template>
  <div class="art-full-height overflow-y-auto">
    <div>
      <div class="max-w-250 mx-auto my-5">
        <!-- 文章标题、类型 -->
        <ElRow :gutter="10">
          <ElCol :span="18">
            <ElInput
              v-model.trim="articleName"
              placeholder="请输入文章标题（最多100个字符）"
              maxlength="100"
            />
          </ElCol>
          <ElCol :span="6">
            <ElSelect v-model="articleType" placeholder="请选择文章类型" filterable>
              <ElOption
                v-for="item in articleTypes"
                :key="item.id"
                :label="item.name"
                :value="item.id"
              />
            </ElSelect>
          </ElCol>
        </ElRow>

        <!-- 富文本编辑器 -->
        <ArtWangEditor v-model="editorHtml" class="mt-2.5" />

        <div class="p-5 mt-5 art-card-xs">
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-4">
              <span class="text-sm text-g-600">作者:</span>
              <ElInput
                v-model="author"
                placeholder="作者姓名"
                :disabled="isAnonymous"
                style="width: 200px"
              />
              <ElTooltip content="匿名发布后，文章将不显示作者信息" placement="top">
                <ElCheckbox v-model="isAnonymous" @change="handleAnonymousChange as any">
                  匿名发布
                </ElCheckbox>
              </ElTooltip>
            </div>

            <div class="flex items-center gap-3">
              <ElButton v-auth="'article:add'" @click="saveAsDraft"> 保存草稿 </ElButton>
              <ElButton v-auth="'article:add'" type="primary" @click="submitAsPublished">
                {{ pageMode === PageModeEnum.Edit ? '更新并发布' : '发布' }}
              </ElButton>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- <div class="box-border w-70 p-5 border border-[var(--art-gray-400)] rounded-lg">
        <div v-for="(item, index) in outlineList" :key="index">
          <p :class="['h-7.5 text-xs leading-7.5 c-p', item.level === 3 && 'pl-2.5']">{{ item.text }}</p>
        </div>
      </div> -->
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { ElMessage } from '@/utils/element'
  import { useDateFormat, useNow } from '@vueuse/core'
  import { useUserStore } from '@/store/modules/user'
  import EmojiText from '@/utils/ui/emojo'
  import { PageModeEnum } from '@/enums/formEnum'
  import { useCommon } from '@/composables'
  import {
    fetchArticleDetail,
    createArticle,
    updateArticle,
    fetchArticleCategories,
    type Article
  } from '@/api/beef/article-sqlite'

  defineOptions({ name: 'ArticlePublish' })

  interface ArticleType {
    id: string
    name: string
  }

  interface UploadResponse {
    data: {
      url: string
    }
  }

  const MAX_IMAGE_SIZE = 2 // MB
  const EMPTY_EDITOR_CONTENT = '<p><br></p>'

  const route = useRoute()
  const router = useRouter()
  const userStore = useUserStore()

  const pageMode = ref<PageModeEnum>(PageModeEnum.Add)
  const articleId = ref<string>('')
  const articleName = ref('')
  const articleType = ref<string>()
  const articleTypes = ref<ArticleType[]>([])
  const editorHtml = ref('')
  const createDate = ref('')
  const cover = ref('')
  const visible = ref(true)
  const author = ref('')
  const isAnonymous = ref(false)

  /**
   * 重置表单到初始状态
   */
  const resetForm = () => {
    articleName.value = ''
    articleType.value = undefined
    editorHtml.value = ''
    createDate.value = ''
    cover.value = ''
    visible.value = true
    isAnonymous.value = false
    articleId.value = ''
    pageMode.value = PageModeEnum.Add
    const currentUser = userStore.getUserInfo
    author.value = currentUser.userName || currentUser.nickName || ''
  }

  /**
   * 初始化页面模式（新增或编辑）
   */
  const initPageMode = () => {
    const { id } = route.query
    pageMode.value = id ? PageModeEnum.Edit : PageModeEnum.Add

    if (pageMode.value === PageModeEnum.Edit && id) {
      articleId.value = String(id)
      getArticleDetail()
    } else {
      resetForm()
      createDate.value = formatDate(useNow().value)
    }
  }

  /**
   * 获取文章分类列表
   */
  const getArticleTypes = async () => {
    try {
      const result = await fetchArticleCategories()
      if (Array.isArray(result)) {
        articleTypes.value = result
          .filter((cat): cat is { id: string; name: string } => typeof cat.id === 'string')
          .map((cat) => ({
            id: cat.id,
            name: cat.name
          }))
      }
    } catch (error) {
      console.error('获取文章分类失败:', error)
      ElMessage.error('获取文章分类失败')
    }
  }

  /**
   * 获取文章详情（编辑模式）
   */
  const getArticleDetail = async () => {
    try {
      const result = await fetchArticleDetail(articleId.value)

      if (result) {
        const article = result
        articleName.value = article.title
        articleType.value = article.category || ''
        editorHtml.value = article.content || ''
        cover.value = article.cover || ''
        visible.value = article.status === 'published'
        author.value = article.author || ''
        isAnonymous.value =
          !article.author || article.author === '匿名作者' || article.author === '匿名用户'
      }
    } catch (error) {
      console.error('获取文章详情失败:', error)
      ElMessage.error('获取文章详情失败')
    }
  }

  /**
   * 处理匿名发布选项变化
   */
  const handleAnonymousChange = (value: boolean) => {
    if (value) {
      // 选择匿名发布，清空作者
      author.value = ''
    } else {
      // 取消匿名发布，恢复当前登录用户姓名（优先 userName，其次 nickName）
      const currentUser = userStore.getUserInfo
      author.value = currentUser.userName || currentUser.nickName || ''
    }
  }

  /**
   * 格式化日期为 YYYY-MM-DD 格式
   */
  const formatDate = (date: string | Date): string => {
    return useDateFormat(date, 'YYYY-MM-DD').value
  }

  /**
   * 验证文章表单数据
   */
  const validateArticle = (): boolean => {
    if (!articleName.value.trim()) {
      ElMessage.error('请输入文章标题')
      return false
    }

    if (!articleType.value) {
      ElMessage.error('请选择文章类型')
      return false
    }

    if (!editorHtml.value || editorHtml.value === EMPTY_EDITOR_CONTENT) {
      ElMessage.error('请输入文章内容')
      return false
    }

    // 封面图片改为可选
    // if (!cover.value) {
    //   ElMessage.error('请上传封面图片')
    //   return false
    // }

    return true
  }

  /**
   * 清理代码块中的多余空格
   */
  const cleanCodeContent = (content: string): string => {
    return content.replace(/(\s*)<\/code>/g, '</code>')
  }

  /**
   * 新增文章（通用方法）
   */
  const addArticle = async (status: 'draft' | 'published') => {
    if (!validateArticle()) return

    try {
      const cleanedContent = cleanCodeContent(editorHtml.value)

      const params: Omit<Article, 'id'> = {
        title: articleName.value,
        category: articleType.value!,
        content: cleanedContent,
        cover: cover.value,
        status: status,
        author: isAnonymous.value ? '' : author.value
      }

      const result = await createArticle(params)

      if (result) {
        ElMessage.success(status === 'published' ? '文章发布成功' : '草稿保存成功')
        router.push({ name: 'ArticleList' })
      }
    } catch (error) {
      console.error('操作失败:', error)
      ElMessage.error(status === 'published' ? '发布文章失败' : '保存草稿失败')
    }
  }

  /**
   * 编辑文章（通用方法）
   */
  const editArticle = async (status: 'draft' | 'published') => {
    if (!validateArticle()) return

    try {
      const cleanedContent = cleanCodeContent(editorHtml.value)

      const params = {
        title: articleName.value,
        category: articleType.value!,
        content: cleanedContent,
        cover: cover.value,
        status: status,
        author: isAnonymous.value ? '' : author.value
      } satisfies Partial<Article>

      const result = await updateArticle(articleId.value, params)

      if (result) {
        ElMessage.success(status === 'published' ? '文章更新并发布成功' : '草稿保存成功')
        router.push({ name: 'ArticleList' })
      }
    } catch (error) {
      console.error('操作失败:', error)
      ElMessage.error(status === 'published' ? '更新文章失败' : '保存草稿失败')
    }
  }

  /**
   * 保存为草稿
   */
  const saveAsDraft = () => {
    if (pageMode.value === PageModeEnum.Edit) {
      editArticle('draft')
    } else {
      addArticle('draft')
    }
  }

  /**
   * 发布文章
   */
  const submitAsPublished = () => {
    if (pageMode.value === PageModeEnum.Edit) {
      editArticle('published')
    } else {
      addArticle('published')
    }
  }

  /**
   * 图片上传成功回调
   */
  const _onSuccess = (response: UploadResponse) => {
    cover.value = response.data.url
    ElMessage.success(`图片上传成功 ${EmojiText[200]}`)
  }

  /**
   * 图片上传失败回调
   */
  const _onError = () => {
    ElMessage.error(`图片上传失败 ${EmojiText[500]}`)
  }

  /**
   * 上传前的文件校验
   */
  const _beforeUpload = (file: File): boolean => {
    const isImage = file.type.startsWith('image/')
    const isLt2M = file.size / 1024 / 1024 < MAX_IMAGE_SIZE

    if (!isImage) {
      ElMessage.error('只能上传图片文件')
      return false
    }

    if (!isLt2M) {
      ElMessage.error(`图片大小不能超过 ${MAX_IMAGE_SIZE}MB`)
      return false
    }

    return true
  }

  const { scrollToTop } = useCommon()

  // 监听路由 query 变化（解决 keep-alive 缓存下切换新增/编辑时内容不重置的问题）
  watch(
    () => route.query.id,
    async () => {
      scrollToTop()
      await getArticleTypes()
      initPageMode()
    }
  )

  onMounted(async () => {
    scrollToTop()
    await getArticleTypes() // 先加载分类，再初始化页面模式（确保编辑回填时下拉选项已就绪）
    initPageMode()
  })
</script>
