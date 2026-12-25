<template>
  <div
    :class="embedded ? 'wechat-panel-embedded' : 'wechat-panel glass-card p-5 h-full min-h-[560px]'"
  >
    <!-- 标题行 -->
    <div class="flex items-center justify-between mb-4">
      <div class="flex items-center gap-2">
        <span class="text-base">💬</span>
        <h3 class="text-sm font-semibold text-text-primary">微信公众号</h3>
      </div>
      <span
        class="flex items-center gap-1.5 text-xs px-2 py-0.5 rounded-full"
        :class="
          wechatStatus.configured
            ? 'bg-success/15 text-success border border-success/20'
            : 'bg-warning/15 text-warning border border-warning/20'
        "
      >
        <span
          class="w-1.5 h-1.5 rounded-full"
          :class="wechatStatus.configured ? 'bg-success' : 'bg-warning'"
        ></span>
        {{ wechatStatus.configured ? '已配置' : '未配置' }}
      </span>
    </div>

    <!-- 监控的公众号列表 -->
    <div class="mb-4">
      <div class="flex items-center justify-between mb-2">
        <span class="text-xs text-text-muted">监控公众号（{{ accounts.length }}）</span>
        <button
          class="flex items-center gap-1 text-xs text-primary hover:text-primary/70 transition-colors cursor-pointer"
          @click="showAddDialog = true"
        >
          <span class="text-base leading-none">+</span>
          添加
        </button>
      </div>

      <!-- 账号为空 -->
      <ElEmpty v-if="accounts.length === 0" :image-size="60">
        <template #description>
          <div class="text-xs text-text-muted">暂无监控公众号</div>
          <ElButton size="small" class="mt-2" @click="showAddDialog = true">添加公众号</ElButton>
        </template>
      </ElEmpty>

      <!-- 账号列表 -->
      <div class="space-y-1.5 max-h-72 overflow-y-auto pr-0.5">
        <div
          v-for="acct in accounts"
          :key="acct.id"
          class="flex items-center gap-2 bg-bg-panel rounded-lg px-3 py-2 group"
        >
          <!-- 启用开关 -->
          <ElSwitch
            :model-value="Boolean(acct.enabled)"
            size="small"
            @change="toggleAccount(acct, $event)"
          />

          <!-- 名称 + gh_id -->
          <div class="flex-1 min-w-0">
            <div
              class="text-xs font-medium truncate transition-colors"
              :class="acct.enabled ? 'text-text-primary' : 'text-text-muted line-through'"
              >{{ acct.name }}</div
            >
            <div class="text-xs text-text-muted truncate">{{ acct.gh_id }}</div>
          </div>

          <!-- 删除按钮（hover 显示） -->
          <button
            class="opacity-0 group-hover:opacity-100 text-danger/60 hover:text-danger transition-all cursor-pointer text-xs flex-shrink-0"
            title="删除此账号"
            @click="confirmDelete(acct)"
            >✕</button
          >
        </div>
      </div>
    </div>

    <!-- 当前配置状态 -->
    <div v-if="wechatStatus.configured" class="mb-4 bg-bg-panel rounded-lg p-3 text-xs space-y-1.5">
      <div class="flex justify-between">
        <span class="text-text-muted">Token</span>
        <span class="text-text-primary font-mono">{{ wechatStatus.token || '—' }}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-text-muted">Cookie</span>
        <span class="text-text-secondary text-right max-w-[140px] truncate">{{
          wechatStatus.cookie_preview
        }}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-text-muted">更新时间</span>
        <span class="text-text-secondary">{{ wechatStatus.updated_at?.slice(0, 16) || '—' }}</span>
      </div>
    </div>

    <!-- 未配置提示 -->
    <div
      v-if="!wechatStatus.configured"
      class="mb-4 bg-warning/10 border border-warning/20 rounded-lg p-3 text-xs text-warning"
    >
      ⚠ 需要微信公众平台登录凭据才能获取文章<br />
      <span class="text-text-muted mt-1 inline-block">请点击下方「配置凭据」按钮填写</span>
    </div>

    <!-- 操作按钮 -->
    <div class="flex gap-2">
      <button
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all duration-200 border border-primary/30 text-primary hover:bg-primary/10 cursor-pointer"
        @click="showConfigDialog = true"
      >
        {{ wechatStatus.configured ? '更新凭据' : '配置凭据' }}
      </button>
      <button
        v-if="wechatStatus.configured"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all duration-200 border border-primary/30 text-primary hover:bg-primary/10 cursor-pointer"
        :disabled="testing"
        @click="handleTest"
      >
        <span
          v-if="testing"
          class="inline-block w-3 h-3 border border-white/30 border-t-white rounded-full animate-spin mr-1"
        ></span>
        {{ testing ? '验证中...' : '验证凭据' }}
      </button>
    </div>

    <!-- 验证结果提示 -->
    <div
      v-if="testResult"
      class="mt-3 p-2.5 rounded-lg text-xs"
      :class="
        testResult.valid
          ? 'bg-success/10 border border-success/20 text-success'
          : 'bg-danger/10 border border-danger/20 text-danger'
      "
    >
      {{ testResult.valid ? '✓' : '✗' }} {{ testResult.msg }}
    </div>

    <!-- 帮助文字 -->
    <div class="mt-4 border-t border-white/5 pt-3 text-xs text-text-muted leading-relaxed">
      <div class="font-medium text-text-secondary mb-1">如何获取 Cookie 和 Token？</div>
      <ol class="space-y-1 list-decimal list-inside">
        <li>浏览器访问 <span class="text-primary">mp.weixin.qq.com</span> 并扫码登录</li>
        <li>F12 打开开发者工具 → Network → 任意请求 → Request Headers → Cookie</li>
        <li
          >从登录后的页面 URL 中提取 <span class="font-mono text-primary">token=XXXXXXXX</span></li
        >
        <li>Cookie 有效期约 <span class="text-warning">7 天</span>，过期后需重新登录更新</li>
      </ol>
    </div>
  </div>

  <!-- ── 配置凭据对话框 ── -->
  <el-dialog
    v-model="showConfigDialog"
    title="配置微信公众平台凭据"
    width="560px"
    :close-on-click-modal="false"
    append-to-body
    :modal-append-to-body="true"
    :z-index="12050"
    class="wechat-dialog"
  >
    <div class="space-y-4">
      <div>
        <label class="block text-sm font-medium text-text-secondary mb-1.5">
          Token <span class="text-danger">*</span>
        </label>
        <el-input
          v-model="form.token"
          placeholder="从登录后的URL中提取，如 ?token=1234567890"
          clearable
        />
        <div class="text-xs text-text-muted mt-1">
          登录后页面 URL 示例：<code class="text-primary"
            >https://mp.weixin.qq.com/cgi-bin/home?t=home/index&lang=zh_CN&token=<strong
              >123456789</strong
            ></code
          >
        </div>
      </div>

      <div>
        <label class="block text-sm font-medium text-text-secondary mb-1.5">
          Cookie <span class="text-danger">*</span>
        </label>
        <el-input
          v-model="form.cookie"
          type="textarea"
          :rows="5"
          placeholder="完整的 Cookie 字符串，如：slave_user=gh_xxx; slave_sid=xxx; ..."
          resize="none"
        />
        <div class="text-xs text-text-muted mt-1">
          F12 → Network → 任意请求头 → 复制 <code class="text-primary">cookie:</code> 的完整值
        </div>
      </div>

      <div class="bg-warning/10 border border-warning/20 rounded-lg p-3 text-xs text-warning">
        ⚠ Cookie 包含登录凭据，请勿泄露。系统仅用于爬取公众号文章，不会进行其他操作。
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <el-button @click="showConfigDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave"> 保存配置 </el-button>
      </div>
    </template>
  </el-dialog>

  <!-- ── 新增账号对话框 ── -->
  <el-dialog
    v-model="showAddDialog"
    title="添加监控公众号"
    width="440px"
    :close-on-click-modal="false"
    append-to-body
    :modal-append-to-body="true"
    :z-index="12050"
    class="wechat-dialog"
  >
    <div class="space-y-4">
      <div>
        <label class="block text-sm font-medium text-text-secondary mb-1.5">
          公众号名称 <span class="text-danger">*</span>
        </label>
        <el-input v-model="addForm.name" placeholder="如：领鲜云冻品" clearable />
      </div>
      <div>
        <label class="block text-sm font-medium text-text-secondary mb-1.5">
          gh_id <span class="text-danger">*</span>
        </label>
        <el-input v-model="addForm.gh_id" placeholder="如：gh_370c168b9fae" clearable />
        <div class="text-xs text-text-muted mt-1">
          在微信公众平台搜索结果的 URL 或接口返回中可以找到
        </div>
      </div>
    </div>
    <template #footer>
      <div class="flex justify-end gap-2">
        <el-button @click="showAddDialog = false">取消</el-button>
        <el-button type="primary" :loading="adding" @click="handleAdd"> 添加 </el-button>
      </div>
    </template>
  </el-dialog>

  <!-- ── 删除确认对话框 ── -->
  <el-dialog
    v-model="showDeleteConfirm"
    title="确认删除"
    width="360px"
    :close-on-click-modal="false"
    append-to-body
    :modal-append-to-body="true"
    :z-index="12050"
    class="wechat-dialog"
  >
    <div class="text-sm text-text-secondary">
      确定要删除公众号「<span class="text-text-primary font-medium">{{
        deletingAccount?.name
      }}</span
      >」的监控吗？<br />
      <span class="text-text-muted text-xs mt-1 inline-block"
        >删除后该账号的历史文章不受影响，但下次爬取不再抓取新文章。</span
      >
    </div>
    <template #footer>
      <div class="flex justify-end gap-2">
        <el-button @click="showDeleteConfirm = false">取消</el-button>
        <el-button type="danger" :loading="deleting" @click="handleDelete"> 确认删除 </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, onMounted, reactive } from 'vue'
  import { ElMessage } from '@/utils/element'
  import api from '@/api/beef/beef-cattle'

  defineProps<{
    embedded?: boolean
  }>()

  interface WechatAccount {
    id?: number
    name: string
    gh_id?: string
    enabled?: boolean | number
    created_at?: string
  }

  // ── 公众号账号列表 ──
  const accounts = ref<WechatAccount[]>([])

  function isWechatAccount(item: unknown): item is WechatAccount {
    return !!item && typeof item === 'object' && 'name' in item
  }

  async function loadAccounts() {
    try {
      const data = await api.fetchWechatAccounts()
      accounts.value = data.filter(isWechatAccount)
    } catch (e) {
      console.error('加载公众号账号失败', e)
    }
  }

  // ── 凭据状态 ──
  const wechatStatus = ref<{
    configured: boolean
    token: string
    cookie_preview: string
    updated_at: string
    note: string
  }>({
    configured: false,
    token: '',
    cookie_preview: '',
    updated_at: '',
    note: ''
  })

  async function loadConfig() {
    try {
      const res = await api.getWechatConfig()
      if (res.code === 200 && res.data) {
        const d = res.data as Record<string, string>
        wechatStatus.value = {
          configured: !!d.configured,
          token: d.token || '',
          cookie_preview: d.cookie_preview || '',
          updated_at: d.updated_at || '',
          note: d.note || ''
        }
      }
    } catch (e) {
      console.error('加载微信配置失败', e)
    }
  }

  // ── 配置凭据 ──
  const showConfigDialog = ref(false)
  const saving = ref(false)
  const testing = ref(false)
  const testResult = ref<{ valid: boolean; msg: string } | null>(null)
  let form = reactive({ cookie: '', token: '' })

  async function handleSave() {
    if (!form.cookie.trim() || !form.token.trim()) {
      ElMessage.warning('Cookie 和 Token 均不能为空')
      return
    }
    saving.value = true
    try {
      const res = await api.saveWechatConfig(form.cookie, form.token)
      if (res.code === 200) {
        ElMessage.success('微信配置已保存')
        showConfigDialog.value = false
        form.cookie = ''
        form.token = ''
        testResult.value = null
        await loadConfig()
      } else {
        ElMessage.error('保存失败，请重试')
      }
    } catch (_e) {
      ElMessage.error('保存失败，请检查网络')
    } finally {
      saving.value = false
    }
  }

  async function handleTest() {
    testing.value = true
    testResult.value = null
    try {
      const res = await api.testWechatConfig()
      if (res.code === 200 && res.data) {
        const d = res.data as Record<string, unknown>
        testResult.value = { valid: !!d.valid, msg: (d.msg as string) || '验证成功' }
      } else {
        testResult.value = {
          valid: false,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          msg: (res as any).msg || (res as any).message || '验证失败'
        }
      }
    } catch (_e) {
      testResult.value = { valid: false, msg: '请求失败，请检查网络' }
    } finally {
      testing.value = false
    }
  }

  // ── 新增账号 ──
  const showAddDialog = ref(false)
  const adding = ref(false)
  const addForm = reactive({ name: '', gh_id: '' })

  async function handleAdd() {
    if (!addForm.name.trim() || !addForm.gh_id.trim()) {
      ElMessage.warning('公众号名称和 gh_id 均不能为空')
      return
    }
    adding.value = true
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const res = (await api.addWechatAccount(addForm.name, addForm.gh_id)) as any
      if (res.code === 200) {
        ElMessage.success(`已添加「${addForm.name}」`)
        showAddDialog.value = false
        addForm.name = ''
        addForm.gh_id = ''
        await loadAccounts()
      } else {
        ElMessage.error(res.data?.msg || res.msg || '添加失败')
      }
    } catch (e: unknown) {
      const msg = (e instanceof Error ? e.message : '') || '添加失败，请检查网络'
      ElMessage.error(msg)
    } finally {
      adding.value = false
    }
  }

  // ── 删除账号 ──
  const showDeleteConfirm = ref(false)
  const deleting = ref(false)
  const deletingAccount = ref<WechatAccount | null>(null)

  function confirmDelete(acct: WechatAccount) {
    deletingAccount.value = acct
    showDeleteConfirm.value = true
  }

  async function handleDelete() {
    if (!deletingAccount.value?.id) return
    deleting.value = true
    try {
      const res = await api.deleteWechatAccount(deletingAccount.value.id)
      if (res.code === 200) {
        ElMessage.success(`已删除「${deletingAccount.value.name}」`)
        showDeleteConfirm.value = false
        deletingAccount.value = null
        await loadAccounts()
      } else {
        ElMessage.error('删除失败，请重试')
      }
    } catch (_e) {
      ElMessage.error('删除失败，请检查网络')
    } finally {
      deleting.value = false
    }
  }

  // ── 启用/禁用账号 ──
  async function toggleAccount(acct: WechatAccount, newEnabled: string | number | boolean) {
    if (!acct.id) return
    const enabled = newEnabled === true
    try {
      const res = await api.toggleWechatAccount(acct.id, enabled)
      if (res.code === 200) {
        acct.enabled = enabled ? 1 : 0
        ElMessage.success(enabled ? `「${acct.name}」已启用` : `「${acct.name}」已禁用`)
      }
    } catch (_e) {
      ElMessage.error('操作失败')
    }
  }

  onMounted(async () => {
    await Promise.all([loadConfig(), loadAccounts()])
  })
</script>

<style scoped>
  .wechat-panel-embedded {
    min-height: 0;
    padding: 0;
  }
</style>
