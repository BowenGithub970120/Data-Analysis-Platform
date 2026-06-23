<!-- 个人中心页面 -->
<template>
  <div class="w-full h-full p-0 bg-transparent border-none shadow-none">
    <div class="relative flex-b mt-2.5 max-md:block max-md:mt-1">
      <div class="w-112 mr-5 max-md:w-full max-md:mr-0">
        <div class="art-card-sm relative p-9 pb-6 overflow-hidden text-center">
          <div class="absolute top-0 left-0 w-full h-50 profile-gradient"></div>
          <div class="relative z-10 mt-30 mx-auto">
            <ArtAvatarUpload
              v-model="form.avatar"
              :default-avatar="avatarPlaceholder"
              :show-tip="false"
              @change="handleAvatarChange"
            />
          </div>
          <h2 class="mt-5 text-xl font-normal">{{ displayName }}</h2>
          <p class="mt-5 text-sm">{{ form.des || '欢迎！' }}</p>

          <div class="w-75 mx-auto mt-7.5 text-left">
            <div class="mt-2.5">
              <ArtSvgIcon icon="ri:mail-line" class="text-g-700" />
              <span class="ml-2 text-sm">{{ form.email || userInfo.email || '-' }}</span>
            </div>
            <div class="mt-2.5">
              <ArtSvgIcon icon="ri:user-3-line" class="text-g-700" />
              <span class="ml-2 text-sm">{{ form.nikeName || userInfo.nickName || '-' }}</span>
            </div>
            <div class="mt-2.5">
              <ArtSvgIcon icon="ri:map-pin-line" class="text-g-700" />
              <span class="ml-2 text-sm">{{ form.address || '-' }}</span>
            </div>
            <div class="mt-2.5">
              <ArtSvgIcon icon="ri:phone-line" class="text-g-700" />
              <span class="ml-2 text-sm">{{ form.mobile || '-' }}</span>
            </div>
          </div>

          <div class="mt-10">
            <h3 class="text-sm font-medium">标签</h3>
            <div class="flex flex-wrap justify-center mt-3.5">
              <div
                v-for="item in displayTags"
                :key="item"
                class="py-1 px-1.5 mr-2.5 mb-2.5 text-xs border border-g-300 rounded"
              >
                {{ item }}
              </div>
            </div>
          </div>
        </div>
      </div>
      <div class="flex-1 overflow-hidden max-md:w-full max-md:mt-3.5">
        <div class="art-card-sm">
          <h1 class="p-4 text-xl font-normal border-b border-g-300">基本设置</h1>

          <ElForm
            ref="ruleFormRef"
            :model="form"
            class="box-border p-5 [&>.el-row_.el-form-item]:w-[calc(50%-10px)] [&>.el-row_.el-input]:w-full [&>.el-row_.el-select]:w-full"
            :rules="rules"
            label-width="86px"
            label-position="top"
          >
            <ElRow>
              <ElFormItem label="姓名" prop="realName">
                <ElInput v-model="form.realName" :disabled="!isEdit" />
              </ElFormItem>
              <ElFormItem label="性别" prop="sex" class="ml-5">
                <ElSelect v-model="form.sex" placeholder="Select" :disabled="!isEdit">
                  <ElOption
                    v-for="item in options"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </ElSelect>
              </ElFormItem>
            </ElRow>

            <ElRow>
              <ElFormItem label="昵称" prop="nikeName">
                <ElInput v-model="form.nikeName" :disabled="!isEdit" />
              </ElFormItem>
              <ElFormItem label="邮箱" prop="email" class="ml-5">
                <ElInput v-model="form.email" disabled placeholder="邮箱不可修改" />
              </ElFormItem>
            </ElRow>

            <ElRow>
              <ElFormItem label="手机" prop="mobile">
                <ElInput v-model="form.mobile" :disabled="!isEdit" />
              </ElFormItem>
              <ElFormItem label="地址" prop="address" class="ml-5">
                <ElInput v-model="form.address" :disabled="!isEdit" />
              </ElFormItem>
            </ElRow>

            <ElFormItem label="个人介绍" prop="des" class="h-32">
              <ElInput v-model="form.des" type="textarea" :rows="4" :disabled="!isEdit" />
            </ElFormItem>

            <ElFormItem label="标签" prop="tags">
              <ElSelect
                v-model="form.tags"
                :disabled="!isEdit"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入后回车添加标签"
                class="w-full"
              >
                <ElOption v-for="item in form.tags" :key="item" :label="item" :value="item" />
              </ElSelect>
            </ElFormItem>

            <div class="flex-c justify-end [&_.el-button]:!w-27.5">
              <ElButton
                v-ripple
                type="primary"
                class="w-22.5"
                :loading="savingProfile"
                @click="edit"
              >
                {{ isEdit ? '保存' : '编辑' }}
              </ElButton>
            </div>
          </ElForm>
        </div>

        <div class="art-card-sm my-5">
          <h1 class="p-4 text-xl font-normal border-b border-g-300">更改密码</h1>

          <ElForm
            ref="pwdFormRef"
            :model="pwdForm"
            :rules="pwdRules"
            class="box-border p-5"
            label-width="86px"
            label-position="top"
          >
            <ElFormItem label="当前密码" prop="password">
              <ElInput
                v-model="pwdForm.password"
                type="password"
                :disabled="!isEditPwd"
                show-password
              />
            </ElFormItem>

            <ElFormItem label="新密码" prop="newPassword">
              <ElInput
                v-model="pwdForm.newPassword"
                type="password"
                :disabled="!isEditPwd"
                show-password
              />
            </ElFormItem>

            <ElFormItem label="确认新密码" prop="confirmPassword">
              <ElInput
                v-model="pwdForm.confirmPassword"
                type="password"
                :disabled="!isEditPwd"
                show-password
              />
            </ElFormItem>

            <div class="flex-c justify-end [&_.el-button]:!w-27.5">
              <ElButton
                v-ripple
                type="primary"
                class="w-22.5"
                :loading="savingPwd"
                @click="editPwd"
              >
                {{ isEditPwd ? '保存' : '编辑' }}
              </ElButton>
            </div>
          </ElForm>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { useUserStore } from '@/store/modules/user'
  import type { FormInstance, FormRules } from '@/utils/element'
  import { updateCurrentUserProfile, updatePassword } from '@/api/auth'
  import { deleteAttachment } from '@/api/system/common'
  import { ElMessage } from '@/utils/element'
  import defaultAvatar from '@imgs/user/avatar.webp'
  import ArtAvatarUpload from '@/components/core/forms/art-avatar-upload/index.vue'

  defineOptions({ name: 'UserCenter' })

  const userStore = useUserStore()
  const userInfo = computed(() => userStore.getUserInfo)

  const avatarPlaceholder = defaultAvatar

  const isEdit = ref(false)
  const isEditPwd = ref(false)
  const date = ref('')
  const ruleFormRef = ref<FormInstance>()
  const pwdFormRef = ref<FormInstance>()
  const savingProfile = ref(false)
  const savingPwd = ref(false)
  const oldAvatarUrl = ref('') // 保存旧头像 URL

  /** 左侧卡片显示名称：优先表单姓名，再昵称，再 store */
  const displayName = computed(
    () =>
      form.realName || form.nikeName || userInfo.value?.userName || userInfo.value?.nickName || '-'
  )

  /** 左侧卡片显示的标签：优先表单标签，无则显示默认 */
  const defaultTagList = ['专注设计', '很有想法', '辣~', '大长腿', '川妹子', '海纳百川']
  const displayTags = computed(() =>
    Array.isArray(form.tags) && form.tags.length > 0 ? form.tags : defaultTagList
  )

  /**
   * 用户信息表单（从 store 初始化，保存时同步到后端与 store）
   */
  const form = reactive<{
    realName: string
    nikeName: string
    email: string
    mobile: string
    address: string
    sex: string
    des: string
    avatar: string
    tags: string[]
  }>({
    realName: '',
    nikeName: '',
    email: '',
    mobile: '',
    address: '',
    sex: '1',
    des: '',
    avatar: '',
    tags: []
  })

  /**
   * 密码修改表单
   */
  const pwdForm = reactive({
    password: '',
    newPassword: '',
    confirmPassword: ''
  })

  /**
   * 表单验证规则
   */
  const rules = reactive<FormRules>({
    realName: [
      { required: true, message: '请输入姓名', trigger: 'blur' },
      { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'blur' }
    ],
    nikeName: [
      { required: true, message: '请输入昵称', trigger: 'blur' },
      { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'blur' }
    ],
    mobile: [{ required: true, message: '请输入手机号码', trigger: 'blur' }],
    address: [{ required: true, message: '请输入地址', trigger: 'blur' }],
    sex: [{ required: true, message: '请选择性别', trigger: 'blur' }]
  })

  /**
   * 性别选项
   */
  const options = [
    { value: '1', label: '男' },
    { value: '2', label: '女' }
  ]

  /** 用 store 用户信息填充表单（address/des 若后端未返回则保留当前表单值，避免被清空） */
  function fillFormFromStore() {
    const u = userInfo.value as Record<string, unknown> | null
    if (!u) return

    form.realName = (u.userName as string) ?? ''
    form.nikeName = (u.nickName as string) ?? ''
    // 优先使用 email 字段，其次 userEmail
    form.email = (u.email as string) ?? (u.userEmail as string) ?? ''
    form.mobile = (u.userPhone as string) ?? ''
    form.sex = (u.userGender as string) ?? '1'
    form.avatar = (u.avatar as string) ?? ''
    form.tags = Array.isArray(u.tags) ? [...(u.tags as string[])] : []
    form.address = (u.address as string) ?? ''
    form.des = (u.des as string) ?? ''

    // 保存旧头像 URL
    oldAvatarUrl.value = form.avatar
  }

  /**
   * 头像更改回调 — 上传即自动保存，无需手动点"编辑→保存"
   */
  async function handleAvatarChange(newUrl: string) {
    savingProfile.value = true
    try {
      const oldUrl = oldAvatarUrl.value
      const { error } = await updateCurrentUserProfile({
        avatar: newUrl,
        oldAvatar: oldUrl || undefined
      })
      if (!error) {
        // 删除旧头像文件（换头像时清理 Storage）
        if (oldUrl && oldUrl !== newUrl) {
          try {
            await deleteAttachment(oldUrl)
          } catch (e) {
            console.warn('删除旧头像失败:', e)
          }
        }
        await userStore.fetchUserInfo()
        fillFormFromStore()
        oldAvatarUrl.value = newUrl
        ElMessage.success('头像已保存')
      } else {
        ElMessage.error('头像保存失败，请重试')
        // 回退到旧头像
        form.avatar = oldUrl || ''
      }
    } catch (err) {
      console.error('[handleAvatarChange] 保存失败:', err)
      ElMessage.error('头像保存失败')
    } finally {
      savingProfile.value = false
    }
  }

  onMounted(() => {
    getDate()
    fillFormFromStore()
  })

  watch(
    () => userInfo.value?.userId,
    () => fillFormFromStore(),
    { immediate: true }
  )

  /**
   * 根据当前时间获取问候语
   */
  const getDate = () => {
    const h = new Date().getHours()

    if (h >= 6 && h < 9) date.value = '早上好'
    else if (h >= 9 && h < 11) date.value = '上午好'
    else if (h >= 11 && h < 13) date.value = '中午好'
    else if (h >= 13 && h < 18) date.value = '下午好'
    else if (h >= 18 && h < 24) date.value = '晚上好'
    else date.value = '很晚了，早点睡'
  }

  /**
   * 基本设置：编辑 / 保存
   * 保存时调用接口更新 app_users，并同步到 store，左侧卡片会随 store 与 form 更新
   */
  const edit = async () => {
    if (isEdit.value) {
      try {
        await ruleFormRef.value?.validate()
      } catch (error: unknown) {
        console.error('[index->edit] error:', error)
        return
      }
      savingProfile.value = true
      try {
        const { error } = await updateCurrentUserProfile({
          userName: form.realName,
          nickName: form.nikeName,
          userPhone: form.mobile,
          userGender: form.sex,
          avatar: form.avatar || undefined,
          oldAvatar: oldAvatarUrl.value || undefined, // 传递旧头像 URL
          tags: form.tags?.length ? form.tags : undefined,
          address: form.address || undefined,
          des: form.des || undefined
          // 注意：不传递 userEmail，邮箱不允许修改
        })
        if (!error) {
          // 删除旧头像文件（换头像时清理 Storage）
          if (oldAvatarUrl.value && oldAvatarUrl.value !== form.avatar) {
            try {
              await deleteAttachment(oldAvatarUrl.value)
            } catch (e) {
              console.warn('删除旧头像失败:', e)
            }
          }

          await userStore.fetchUserInfo()
          // 重新填充表单，确保与最新store数据同步
          fillFormFromStore()

          // 更新旧头像 URL
          oldAvatarUrl.value = form.avatar

          // 同步更新文章作者名
          await syncArticleAuthorName()

          isEdit.value = false
          ElMessage.success('个人信息已保存')
        }
      } finally {
        savingProfile.value = false
      }
    } else {
      isEdit.value = true
    }
  }

  /**
   * 同步更新所有文章的作者名
   * 当用户修改姓名时，更新其所有文章的作者字段
   */
  async function syncArticleAuthorName() {
    try {
      const { updateArticleAuthor, updateCommentAuthor } = await import('@/api/beef/article-sqlite')

      // 旧的作者名（修改前 store 里的显示名）
      const oldAuthorName = userInfo.value?.nickName || userInfo.value?.userName || ''
      // 新的作者名（修改后的姓名）
      const newAuthorName = form.nikeName || form.realName || ''

      if (!oldAuthorName || !newAuthorName || oldAuthorName === newAuthorName) {
        return
      }

      // 调用后端 API 批量更新文章和评论的作者名
      await updateArticleAuthor(oldAuthorName, newAuthorName)
      await updateCommentAuthor(oldAuthorName, newAuthorName)
    } catch (error) {
      console.warn('同步文章作者名失败:', error)
    }
  }

  /**
   * 更改密码：编辑 / 保存
   * 保存时调用 Supabase Auth 更新密码
   */
  const pwdRules: FormRules = {
    newPassword: [
      { required: true, message: '请输入新密码', trigger: 'blur' },
      { min: 6, message: '密码至少 6 位', trigger: 'blur' }
    ],
    confirmPassword: [
      { required: true, message: '请再次输入新密码', trigger: 'blur' },
      {
        validator: (_rule, value, cb) => {
          if (value !== pwdForm.newPassword) cb(new Error('两次输入的密码不一致'))
          else cb()
        },
        trigger: 'blur'
      }
    ]
  }

  const editPwd = async () => {
    if (isEditPwd.value) {
      try {
        await pwdFormRef.value?.validate()
      } catch (error: unknown) {
        console.error('[index->editPwd] error:', error)
        return
      }
      savingPwd.value = true
      try {
        const result = await updatePassword(pwdForm.newPassword)
        if (!('error' in result) || !result.error) {
          pwdForm.password = ''
          pwdForm.newPassword = ''
          pwdForm.confirmPassword = ''
          isEditPwd.value = false
        }
      } finally {
        savingPwd.value = false
      }
    } else {
      isEditPwd.value = true
    }
  }
</script>

<style scoped lang="scss">
  .profile-gradient {
    position: relative;
    overflow: hidden;

    // 基础渐变层 - 柔和的主题色过渡
    background: linear-gradient(
      160deg,
      color-mix(in srgb, var(--el-color-primary) 85%, white) 0%,
      color-mix(in srgb, var(--el-color-primary) 70%, white) 35%,
      color-mix(in srgb, var(--el-color-primary) 55%, white) 65%,
      color-mix(in srgb, var(--el-color-primary) 40%, white) 100%
    );
    transition: background 0.6s cubic-bezier(0.4, 0, 0.2, 1);

    // 第一层：柔和的光晕效果
    &::before {
      position: absolute;
      top: -50%;
      left: -50%;
      width: 200%;
      height: 200%;
      content: '';
      background:
        radial-gradient(circle at 30% 40%, rgb(255 255 255 / 25%) 0%, transparent 35%),
        radial-gradient(circle at 70% 60%, rgb(255 255 255 / 18%) 0%, transparent 40%),
        radial-gradient(circle at 50% 80%, rgb(255 255 255 / 15%) 0%, transparent 30%);
      opacity: 0.8;
      animation: float 20s ease-in-out infinite;
    }

    // 第二层：细腻的网格纹理
    &::after {
      position: absolute;
      inset: 0;
      content: '';
      background-image:
        linear-gradient(rgb(255 255 255 / 3%) 1px, transparent 1px),
        linear-gradient(90deg, rgb(255 255 255 / 3%) 1px, transparent 1px);
      background-size: 50px 50px;
      opacity: 0.4;
    }
  }

  // 浮动动画 - 更自然的流动感
  @keyframes float {
    0%,
    100% {
      transform: translate(0, 0) rotate(0deg);
    }

    33% {
      transform: translate(30px, -30px) rotate(5deg);
    }

    66% {
      transform: translate(-20px, 20px) rotate(-5deg);
    }
  }

  // 暗色模式 - 更深邃优雅
  :deep(.dark) .profile-gradient {
    background: linear-gradient(
      160deg,
      color-mix(in srgb, var(--el-color-primary) 45%, black) 0%,
      color-mix(in srgb, var(--el-color-primary) 35%, black) 35%,
      color-mix(in srgb, var(--el-color-primary) 25%, black) 65%,
      color-mix(in srgb, var(--el-color-primary) 18%, black) 100%
    );

    &::before {
      background:
        radial-gradient(circle at 30% 40%, rgb(255 255 255 / 8%) 0%, transparent 35%),
        radial-gradient(circle at 70% 60%, rgb(255 255 255 / 5%) 0%, transparent 40%),
        radial-gradient(circle at 50% 80%, rgb(255 255 255 / 4%) 0%, transparent 30%);
      opacity: 0.6;
    }

    &::after {
      background-image:
        linear-gradient(rgb(255 255 255 / 1.5%) 1px, transparent 1px),
        linear-gradient(90deg, rgb(255 255 255 / 1.5%) 1px, transparent 1px);
      opacity: 0.3;
    }
  }

  // 头像容器增强
  .art-card-sm {
    backdrop-filter: blur(10px);
    transition: transform 0.3s ease;

    &:hover {
      transform: translateY(-2px);
    }
  }
</style>
