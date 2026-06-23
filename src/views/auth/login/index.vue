<!-- 登录页面 -->
<template>
  <div class="auth-cosmos-page relative w-full h-screen overflow-hidden">
    <!-- CSS 深空渐变底色 -->
    <div class="auth-cosmos-bg" />
    <!-- Canvas 节点连线动画 -->
    <LoginParticlesBg />

    <!-- 右上角工具栏 (暗色文字适配) -->
    <AuthTopBar class="auth-topbar-dark" />

    <!-- 模态卡片 -->
    <div class="auth-right-wrap">
        <div class="form">
          <h3 class="title">{{ $t('login.title') }}</h3>
          <p class="sub-title">{{ $t('login.subTitle') }}</p>
          <ElForm
            ref="formRef"
            :key="formKey"
            :model="formData"
            :rules="rules"
            class="mt-[25px]"
            @keyup.enter="handleSubmit"
          >
            <!--            <ElFormItem prop="account">
              <ElSelect v-model="formData.account" @change="setupAccount">
                <ElOption
                  v-for="account in accounts"
                  :key="account.key"
                  :label="account.label"
                  :value="account.key"
                >
                  <span>{{ account.label }}</span>
                </ElOption>
              </ElSelect>
            </ElFormItem>
            <ElFormItem prop="username">
              <ElInput
                class="custom-height"
                :placeholder="$t('login.placeholder.username')"
                v-model.trim="formData.username"
              />
            </ElFormItem>
            -->
            <ElFormItem prop="email">
              <ElInput
                v-model.trim="formData.email"
                class="custom-height"
                :placeholder="$t('login.placeholder.email')"
              />
            </ElFormItem>
            <ElFormItem prop="password">
              <ElInput
                v-model.trim="formData.password"
                class="custom-height"
                :placeholder="$t('login.placeholder.password')"
                type="password"
                autocomplete="off"
                show-password
              />
            </ElFormItem>

            <!-- 拖拽验证 -->
            <div class="relative pb-5 mt-6">
              <div
                class="relative z-[2] overflow-hidden select-none rounded-lg tad-300"
                :class="isPassing || !isClickPass
                  ? 'border border-white/[0.06]'
                  : 'border !border-[var(--art-error)]'"
              >
                <ArtDragVerify
                  ref="dragVerify"
                  v-model:value="isPassing"
                  :text="$t('login.sliderText')"
                  text-color="rgba(255,255,255,0.5)"
                  :success-text="$t('login.sliderSuccessText')"
                  progress-bar-bg="var(--main-color)"
                  background="rgba(255,255,255,0.07)"
                  handler-bg="rgba(255,255,255,0.9)"
                />
              </div>
            </div>

            <div class="flex-cb mt-2 text-sm">
              <RouterLink class="text-theme" :to="{ name: 'ForgetPassword' }">{{
                $t('login.forgetPwd')
              }}</RouterLink>
            </div>

            <div style="margin-top: 30px">
              <ElButton
                v-ripple
                class="w-full custom-height"
                type="primary"
                :loading="loading"
                @click="handleSubmit"
              >
                {{ $t('login.btnText') }}
              </ElButton>
            </div>

            <div class="mt-5 text-sm text-gray-600">
              <span>{{ $t('login.noAccount') }}</span>
              <RouterLink class="text-theme" :to="{ name: 'Register' }">{{
                $t('login.register')
              }}</RouterLink>
            </div>
          </ElForm>
        </div>
      </div>
  </div>
</template>

<script setup lang="ts">
  import AppConfig from '@/config'
  import { useUserStore } from '@/store/modules/user'
  import { useI18n } from 'vue-i18n'
  import { HttpError } from '@/utils/http/error'
  import { ElNotification, type FormInstance, type FormRules } from '@/utils/element'
  import { useSettingStore } from '@/store/modules/setting'
  import { login, isNetworkError, getAuthErrorMessage } from '@/api/auth'
  import { preloadRoutes } from '@/utils/navigation/preload'

  const getErrorMessage = (error: unknown): string => {
    if (error instanceof Error) return error.message
    return String(error)
  }

  /**
   * Open Redirect 防护：严格校验 redirect 参数
   * 仅允许站内相对路径（以 / 开头但不以 // 开头）
   * 完全拒绝任何包含协议、域名或 // 的跳转，防止钓鱼攻击
   */
  function getSafeRedirect(redirect: string | undefined | null): string {
    if (!redirect) return '/'
    // 拒绝包含协议（http://, https://, //）的跳转
    if (/^(https?:|\/\/)/.test(redirect)) return '/'
    // 拒绝包含 @ 符号（可用于伪造域名如 //evil.com@safe.com）
    if (redirect.includes('@')) return '/'
    // 仅允许以 / 开头的站内路径
    if (!redirect.startsWith('/')) return '/'
    return redirect
  }

  defineOptions({ name: 'Login' })

  const settingStore = useSettingStore()
  const { isDark } = storeToRefs(settingStore)
  const { t, locale } = useI18n()
  const formKey = ref(0)

  // 监听语言切换，重置表单
  watch(locale, () => {
    formKey.value++
  })

  type AccountKey = 'super' | 'admin' | 'user'

  const dragVerify = ref()

  const userStore = useUserStore()
  const router = useRouter()
  const route = useRoute()
  const isPassing = ref(false)
  const isClickPass = ref(false)

  const systemName = AppConfig.systemInfo.name
  const formRef = ref<FormInstance>()

  const formData = reactive({
    account: '',
    username: '',
    email: '',
    password: ''
  })

  const rules = computed<FormRules>(() => ({
    username: [{ required: true, message: t('login.placeholder.username'), trigger: 'blur' }],
    email: [
      { required: true, message: t('login.placeholder.email') || '请输入邮箱', trigger: 'blur' },
      { type: 'email', message: '请输入有效的邮箱地址', trigger: ['blur', 'change'] }
    ],
    password: [{ required: true, message: t('login.placeholder.password'), trigger: 'blur' }]
  }))

  const loading = ref(false)

  onMounted(() => {
    // 页面挂载初始化（如需预填账号可在此处添加逻辑）
  })

  // 登录
  const handleSubmit = async () => {
    if (!formRef.value) return

    try {
      // 表单验证
      const valid = await formRef.value.validate()
      if (!valid) return

      // 拖拽验证
      if (!isPassing.value) {
        isClickPass.value = true
        return
      }

      loading.value = true

      // 登录请求
      const { email, password } = formData

      const params: Api.Auth.RegisterParams = {
        email,
        password
      }

      const result = await login(params)

      // 检查响应数据（auth.ts login() 直接返回 { user, session }）
      if (!result || !result.session) {
        console.error('[Login] 登录失败，无效的响应数据:', result)
        throw new Error('登录失败，请检查账号密码')
      }

      // Supabase Session 使用下划线命名
      const { access_token } = result.session

      // 验证token
      if (!access_token) {
        throw new Error('登录失败 - 未获取到访问令牌')
      }

      // 存储登录状态
      userStore.setLoginStatus(true)

      // 并行加载用户信息、字典和按钮权限
      await Promise.all([
        userStore.fetchUserInfo(),
        userStore.fetchDictList(),
        userStore.fetchButtonPermissions()
      ])

      // 🚀 预加载路由（关键优化：在跳转前注册路由）
      await preloadRoutes()

      // 登录成功处理
      showLoginSuccessNotice()

      // 获取 redirect 参数，严格校验：仅允许站内相对路径，完全拒绝外部域名跳转
      const rawRedirect = route.query.redirect as string
      const safeRedirect = getSafeRedirect(rawRedirect)
      await router.push(safeRedirect)
    } catch (error: unknown) {
      // 处理 HttpError（来自 Axios 拦截器）
      if (error instanceof HttpError) {
        ElMessage.error(error.message || '登录失败，请稍后重试')
      } else if (isNetworkError(error)) {
        // 网络不可用：清晰提示，不打印 stack trace
        ElMessage.error('网络连接失败，请检查网络后重试')
        console.warn('[Login] 网络不可用，无法连接到认证服务')
      } else {
        // 其他错误：展示友好消息
        const friendlyMsg = getAuthErrorMessage(error)
        ElMessage.error(friendlyMsg)
        // 仅对非网络错误打印完整堆栈，便于调试
        console.error('[Login] 登录异常:', error)
      }
    } finally {
      loading.value = false
      resetDragVerify()
    }
  }

  // 重置拖拽验证
  const resetDragVerify = () => {
    dragVerify.value?.reset?.()
  }

  // 登录成功提示
  const showLoginSuccessNotice = () => {
    setTimeout(() => {
      ElNotification({
        title: t('login.success.title'),
        type: 'success',
        duration: 2500,
        zIndex: 10000,
        message: `${t('login.success.message')}, ${systemName}!`
      })
    }, 1000)
  }
</script>

<style scoped>
  @import './style.css';
</style>

<style lang="scss" scoped>
  :deep(.el-select__wrapper) {
    height: 40px !important;
  }
</style>

<!-- 深空背景全局适配: 共用 cosmos-form.css -->
<style lang="scss">
  @import '../cosmos-form.css';
</style>
