<!-- 锁屏 -->
<template>
  <div class="layout-lock-screen">
    <!-- 开发者工具警告覆盖层 -->
    <div
      v-if="showDevToolsWarning"
      class="fixed top-0 left-0 z-[999999] flex-cc w-full h-full text-white bg-gradient-to-br from-[#1e1e1e] to-black animate-fade-in"
    >
      <div class="p-5 text-center select-none">
        <div class="mb-7.5 text-5xl">🔒</div>
        <h1 class="m-0 mb-5 text-3xl font-semibold text-danger">系统已锁定</h1>
        <p class="max-w-125 m-0 text-lg leading-relaxed text-white">
          检测到开发者工具已打开<br />
          为了系统安全，请关闭开发者工具后继续使用
        </p>
        <div class="mt-7.5 text-sm text-gray-300">Security Lock Activated</div>
      </div>
    </div>

    <!-- 锁屏弹窗 -->
    <div v-if="!isLock">
      <ElDialog v-model="visible" :width="370" :show-close="false" @open="handleDialogOpen">
        <div class="flex-c flex-col">
          <img class="w-16 h-16 rounded-full" :src="lockScreenAvatar" alt="用户头像" />
          <div class="mt-7.5 mb-3.5 text-base font-medium">{{ userInfo.userName }}</div>
          <ElForm
            ref="formRef"
            :model="formData"
            :rules="rules"
            class="w-[90%]"
            @submit.prevent="handleLock"
          >
            <ElFormItem prop="password">
              <ElInput
                ref="lockInputRef"
                v-model="formData.password"
                type="password"
                :placeholder="$t('lockScreen.lock.inputPlaceholder')"
                :show-password="true"
                autocomplete="new-password"
                class="w-full mt-9"
                @keyup.enter="handleLock"
              >
                <template #suffix>
                  <ElIcon class="c-p" @click="handleLock">
                    <Lock />
                  </ElIcon>
                </template>
              </ElInput>
            </ElFormItem>
            <ElButton v-ripple type="primary" class="w-full mt-0.5" @click="handleLock">
              {{ $t('lockScreen.lock.btnText') }}
            </ElButton>
          </ElForm>
        </div>
      </ElDialog>
    </div>

    <!-- 解锁界面 -->
    <div v-else class="unlock-content">
      <div class="flex-c flex-col w-80">
        <img class="w-16 h-16 mt-5 rounded-full" :src="lockScreenAvatar" alt="用户头像" />
        <div class="mt-3 mb-3.5 text-base font-medium">
          {{ userInfo.userName }}
        </div>
        <ElForm
          ref="unlockFormRef"
          :model="unlockForm"
          :rules="rules"
          class="w-full !px-2.5"
          @submit.prevent="handleUnlock"
        >
          <ElFormItem prop="password">
            <ElInput
              ref="unlockInputRef"
              v-model="unlockForm.password"
              type="password"
              :placeholder="$t('lockScreen.unlock.inputPlaceholder')"
              :show-password="true"
              autocomplete="new-password"
              class="mt-5"
            >
              <template #suffix>
                <ElIcon class="c-p" @click="handleUnlock">
                  <Unlock />
                </ElIcon>
              </template>
            </ElInput>
          </ElFormItem>

          <ElButton v-ripple type="primary" class="w-full mt-2" @click="handleUnlock">
            {{ $t('lockScreen.unlock.btnText') }}
          </ElButton>
          <div class="w-full text-center">
            <ElButton
              text
              class="mt-2.5 !text-g-600 hover:!text-theme hover:!bg-transparent"
              @click="toLogin"
            >
              {{ $t('lockScreen.unlock.backBtnText') }}
            </ElButton>
          </div>
        </ElForm>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { toRef } from 'vue'
  import { Lock, Unlock } from '@element-plus/icons-vue'
  import type { FormInstance, FormRules } from '@/utils/element'
  import { useI18n } from 'vue-i18n'
  import { useUserStore } from '@/store/modules/user'
  import { mittBus } from '@/utils/sys'
  import defaultAvatar from '@imgs/user/avatar.webp'

  // 国际化
  const { t } = useI18n()

  // ── Web Crypto API 加密工具（替代 crypto-js）──────────────────────────────
  // 安全密钥：SHA-256 派生 → 导入为 AES-CBC raw key
  // salt 存储在 localStorage，不同部署环境自动不同，且不在构建产物中暴露。
  const ENCRYPT_KEY = ref<CryptoKey | null>(null)
  let cryptoReady = false

  async function initCrypto() {
    if (cryptoReady) return
    // 非 Secure Context 下 crypto.subtle 不可用，锁屏功能降级为跳过加密
    if (!crypto.subtle) {
      console.warn('[ArtScreenLock] crypto.subtle 不可用（非 Secure Context），锁屏加密已降级')
      cryptoReady = true
      return
    }
    const storageKey = 'art-lock-salt-v2'
    let salt = localStorage.getItem(storageKey)
    if (!salt) {
      // 生成 64 字符随机 salt（32 bytes hex）
      const arr = new Uint8Array(32)
      crypto.getRandomValues(arr)
      salt = Array.from(arr, (b) => b.toString(16).padStart(2, '0')).join('')
      localStorage.setItem(storageKey, salt)
    }
    const origin = typeof window !== 'undefined' ? window.location.origin : 'art-platform'
    const input = `art-lock:v5:${origin}:${salt}`
    const hashBytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(input))
    ENCRYPT_KEY.value = await crypto.subtle.importKey(
      'raw',
      hashBytes,
      { name: 'AES-CBC' },
      false,
      ['encrypt', 'decrypt']
    )
    cryptoReady = true
  }

  /**
   * AES-CBC 加密：随机 IV（16B）+ 密文 → Base64
   * 与旧的 crypto-js 格式不兼容（新加密使用 v5 salt 和 raw key），
   * 旧锁屏密码将失效，用户可通过「回到登录」重新认证。
   */
  async function webEncrypt(plainText: string): Promise<string> {
    if (!crypto.subtle || !ENCRYPT_KEY.value) throw new Error('Crypto not initialized')
    const iv = crypto.getRandomValues(new Uint8Array(16))
    const data = new TextEncoder().encode(plainText)
    const cipherBuf = await crypto.subtle.encrypt({ name: 'AES-CBC', iv }, ENCRYPT_KEY.value, data)
    const combined = new Uint8Array(iv.length + cipherBuf.byteLength)
    combined.set(iv)
    combined.set(new Uint8Array(cipherBuf), iv.length)
    return btoa(String.fromCharCode(...combined))
  }

  async function webDecrypt(cipherBase64: string): Promise<string> {
    if (!crypto.subtle || !ENCRYPT_KEY.value) throw new Error('Crypto not initialized')
    const combined = Uint8Array.from(atob(cipherBase64), (c) => c.charCodeAt(0))
    const iv = combined.slice(0, 16)
    const cipherText = combined.slice(16)
    const plainBuf = await crypto.subtle.decrypt(
      { name: 'AES-CBC', iv },
      ENCRYPT_KEY.value,
      cipherText
    )
    return new TextDecoder().decode(plainBuf)
  }

  // Store
  const userStore = useUserStore()
  const userInfo = toRef(userStore, 'info')
  const lockPassword = toRef(userStore, 'lockPassword')
  const isLock = toRef(userStore, 'isLock')

  // 锁屏幕头像：优先用户上传的头像，回退到默认头像
  const lockScreenAvatar = computed(() => userInfo.value?.avatar || defaultAvatar)

  // 响应式数据
  const visible = ref<boolean>(false)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const lockInputRef = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const unlockInputRef = ref<any>(null)
  const showDevToolsWarning = ref<boolean>(false)

  // 表单相关
  const formRef = ref<FormInstance>()
  const unlockFormRef = ref<FormInstance>()

  const formData = reactive({
    password: ''
  })

  const unlockForm = reactive({
    password: ''
  })

  // 表单验证规则
  const rules = computed<FormRules>(() => ({
    password: [
      {
        required: true,
        message: t('lockScreen.lock.inputPlaceholder'),
        trigger: 'blur'
      }
    ]
  }))

  // 检测是否为移动设备
  const isMobile = () => {
    return /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(
      navigator.userAgent
    )
  }

  // 添加禁用控制台的函数
  const disableDevTools = () => {
    // 禁用右键菜单
    const handleContextMenu = (e: Event) => {
      if (isLock.value) {
        e.preventDefault()
        e.stopPropagation()
        return false
      }
    }
    document.addEventListener('contextmenu', handleContextMenu, true)

    // 禁用开发者工具相关快捷键
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isLock.value) return

      // 禁用 F12
      if (e.key === 'F12') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+Shift+I/J/C/K (开发者工具)
      if (e.ctrlKey && e.shiftKey) {
        const key = e.key.toLowerCase()
        if (['i', 'j', 'c', 'k'].includes(key)) {
          e.preventDefault()
          e.stopPropagation()
          return false
        }
      }

      // 禁用 Ctrl+U (查看源代码)
      if (e.ctrlKey && e.key.toLowerCase() === 'u') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+S (保存页面)
      if (e.ctrlKey && e.key.toLowerCase() === 's') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+A (全选)
      if (e.ctrlKey && e.key.toLowerCase() === 'a') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+P (打印)
      if (e.ctrlKey && e.key.toLowerCase() === 'p') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+F (查找)
      if (e.ctrlKey && e.key.toLowerCase() === 'f') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Alt+Tab (切换窗口)
      if (e.altKey && e.key === 'Tab') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+Tab (切换标签页)
      if (e.ctrlKey && e.key === 'Tab') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+W (关闭标签页)
      if (e.ctrlKey && e.key.toLowerCase() === 'w') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+R 和 F5 (刷新页面)
      if ((e.ctrlKey && e.key.toLowerCase() === 'r') || e.key === 'F5') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }

      // 禁用 Ctrl+Shift+R (强制刷新)
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'r') {
        e.preventDefault()
        e.stopPropagation()
        return false
      }
    }
    document.addEventListener('keydown', handleKeyDown, true)

    // 禁用选择文本
    const handleSelectStart = (e: Event) => {
      if (isLock.value) {
        e.preventDefault()
        return false
      }
    }
    document.addEventListener('selectstart', handleSelectStart, true)

    // 禁用拖拽
    const handleDragStart = (e: Event) => {
      if (isLock.value) {
        e.preventDefault()
        return false
      }
    }
    document.addEventListener('dragstart', handleDragStart, true)

    // 监听开发者工具打开状态（仅在桌面端启用）
    let devtools = { open: false }
    const threshold = 160
    let devToolsInterval: ReturnType<typeof setInterval> | null = null

    const checkDevTools = () => {
      if (!isLock.value || isMobile()) return

      const isDevToolsOpen =
        window.outerHeight - window.innerHeight > threshold ||
        window.outerWidth - window.innerWidth > threshold

      if (isDevToolsOpen && !devtools.open) {
        devtools.open = true
        showDevToolsWarning.value = true
      } else if (!isDevToolsOpen && devtools.open) {
        devtools.open = false
        showDevToolsWarning.value = false
      }
    }

    // 仅在桌面端启用开发者工具检测
    if (!isMobile()) {
      devToolsInterval = setInterval(checkDevTools, 500)
    }

    // 返回清理函数
    return () => {
      document.removeEventListener('contextmenu', handleContextMenu, true)
      document.removeEventListener('keydown', handleKeyDown, true)
      document.removeEventListener('selectstart', handleSelectStart, true)
      document.removeEventListener('dragstart', handleDragStart, true)
      if (devToolsInterval) {
        clearInterval(devToolsInterval)
      }
    }
  }

  // 工具函数
  const verifyPassword = async (
    inputPassword: string,
    storedPassword: string
  ): Promise<boolean> => {
    try {
      const decryptedPassword = await webDecrypt(storedPassword)
      return inputPassword === decryptedPassword
    } catch (error) {
      console.error('密码解密失败:', error)
      return false
    }
  }

  // 事件处理函数
  const handleKeydown = (event: KeyboardEvent) => {
    if (event.altKey && event.key.toLowerCase() === '¬') {
      event.preventDefault()
      visible.value = true
    }
  }

  const handleDialogOpen = () => {
    setTimeout(() => {
      lockInputRef.value?.input?.focus()
    }, 100)
  }

  const handleLock = async () => {
    if (!formRef.value) return

    try {
      await formRef.value.validate()
    } catch (fields) {
      console.error('表单验证失败:', fields)
      return
    }

    const encryptedPassword = await webEncrypt(formData.password)
    userStore.setLockStatus(true)
    userStore.setLockPassword(encryptedPassword)
    visible.value = false
    formData.password = ''
  }

  const handleUnlock = async () => {
    if (!unlockFormRef.value) return

    try {
      await unlockFormRef.value.validate()
    } catch (fields) {
      console.error('表单验证失败:', fields)
      return
    }

    const isValid = await verifyPassword(unlockForm.password, lockPassword.value)

    if (isValid) {
      try {
        userStore.setLockStatus(false)
        userStore.setLockPassword('')
        unlockForm.password = ''
        visible.value = false
        showDevToolsWarning.value = false
      } catch (error) {
        console.error('更新store失败:', error)
      }
    } else {
      // 触发抖动动画
      const inputElement = unlockInputRef.value?.$el
      if (inputElement) {
        inputElement.classList.add('shake-animation')
        setTimeout(() => {
          inputElement.classList.remove('shake-animation')
        }, 300)
      }
      ElMessage.error(t('lockScreen.pwdError'))
      unlockForm.password = ''
    }
  }

  const toLogin = () => {
    userStore.logOut()
  }

  const openLockScreen = () => {
    visible.value = true
  }

  // 监听锁屏状态变化
  watch(isLock, (newValue) => {
    if (newValue) {
      document.body.style.overflow = 'hidden'
      setTimeout(() => {
        unlockInputRef.value?.input?.focus()
      }, 100)
    } else {
      document.body.style.overflow = 'auto'
      showDevToolsWarning.value = false
    }
  })

  // 存储清理函数
  let cleanupDevTools: (() => void) | null = null

  // 生命周期钩子
  onMounted(() => {
    // 异步初始化加密模块（不阻塞渲染）
    initCrypto()

    mittBus.on('openLockScreen', openLockScreen)
    document.addEventListener('keydown', handleKeydown)

    if (isLock.value) {
      visible.value = true
      setTimeout(() => {
        unlockInputRef.value?.input?.focus()
      }, 100)
    }

    // 初始化禁用开发者工具功能
    cleanupDevTools = disableDevTools()
  })

  onUnmounted(() => {
    document.removeEventListener('keydown', handleKeydown)
    document.body.style.overflow = 'auto'
    // 清理禁用开发者工具的事件监听器
    if (cleanupDevTools) {
      cleanupDevTools()
      cleanupDevTools = null
    }
  })
</script>

<style lang="scss" scoped>
  .layout-lock-screen :deep(.el-dialog) {
    border-radius: var(--radius-lg);
  }

  .unlock-content {
    position: fixed;
    inset: 0;
    z-index: 2500;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    background-color: var(--default-box-color);
    background-image: url('@imgs/lock/bg_light.webp');
    background-size: cover;
    transition: transform 0.3s ease-in-out;
  }

  .dark {
    .unlock-content {
      background-image: url('@imgs/lock/bg_dark.webp');
    }
  }

  @keyframes fade-in {
    from {
      opacity: 0;
      transform: scale(0.9);
    }

    to {
      opacity: 1;
      transform: scale(1);
    }
  }

  .animate-fade-in {
    animation: fade-in 0.3s ease-in-out;
  }

  @keyframes shake {
    0%,
    100% {
      transform: translateX(0);
    }

    10%,
    30%,
    50%,
    70%,
    90% {
      transform: translateX(-10px);
    }

    20%,
    40%,
    60%,
    80% {
      transform: translateX(10px);
    }
  }

  .shake-animation {
    animation: shake 0.5s ease-in-out;
  }
</style>
