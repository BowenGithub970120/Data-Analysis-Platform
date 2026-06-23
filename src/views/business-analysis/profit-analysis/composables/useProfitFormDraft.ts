import { ref, watch, type Ref } from 'vue'
import { saveDraft, fetchDraft, deleteDraft } from '@/api/business/profit-analysis'
import { AUTO_SAVE_DELAY } from '../utils/constants'
import type { ProfitFormData } from '../utils/types'

interface DraftUser {
  userId: string | number | null
  userEmail: string | null
}

export function useProfitFormDraft(
  form: ProfitFormData,
  currentStep: Ref<number>,
  visible: () => boolean,
  isEdit: () => boolean,
  currentUser: () => DraftUser,
  emit: (event: string, ...args: unknown[]) => void
) {
  const savingDraft = ref(false)
  const draftDeletedFlag = ref(false)
  const autoSaveTimer = ref<ReturnType<typeof setTimeout> | null>(null)

  // 构建草稿数据
  const buildDraftData = () => ({
    form: JSON.parse(JSON.stringify(form)),
    timestamp: new Date().toISOString()
  })

  // 自动保存草稿
  watch(
    () => form,
    () => {
      if (!visible() || isEdit() || draftDeletedFlag.value) return
      if (autoSaveTimer.value) clearTimeout(autoSaveTimer.value)
      autoSaveTimer.value = setTimeout(() => saveDraftToDb(), AUTO_SAVE_DELAY)
    },
    { deep: true }
  )

  // 步骤切换时保存草稿
  watch(
    () => currentStep.value,
    () => {
      if (!visible() || isEdit() || draftDeletedFlag.value) return
      saveDraftToDb()
    }
  )

  const saveDraftToDb = async () => {
    const u = currentUser()
    if (!u.userId || !u.userEmail) return
    try {
      await saveDraft({
        userId: String(u.userId),
        userEmail: u.userEmail,
        draftData: buildDraftData(),
        currentStep: currentStep.value
      })
    } catch (error) {
      console.error('草稿保存失败:', error)
    }
  }

  const handleManualSaveDraft = async () => {
    const u = currentUser()
    if (!u.userId || !u.userEmail) {
      ElMessage.warning('用户信息不完整，无法保存草稿')
      return
    }
    if (isEdit()) {
      ElMessage.info('编辑模式下无需保存草稿')
      return
    }
    savingDraft.value = true
    try {
      await saveDraft({
        userId: String(u.userId),
        userEmail: u.userEmail,
        draftData: buildDraftData(),
        currentStep: currentStep.value
      })
      ElMessage.success('草稿保存成功')
    } catch (error) {
      console.error('草稿保存失败:', error)
      ElMessage.error('草稿保存失败')
    } finally {
      savingDraft.value = false
    }
  }

  const loadDraftFromDb = async () => {
    const u = currentUser()
    if (!u.userId) return
    try {
      const draftData = await fetchDraft(String(u.userId))
      if (!draftData) return

      const savedTime = new Date(draftData.updateTime || Date.now()).toLocaleDateString('zh-CN')

      ElMessageBox.confirm(`检测到未完成的草稿（保存于 ${savedTime}），是否恢复？`, '提示', {
        confirmButtonText: '恢复',
        cancelButtonText: '放弃',
        type: 'info'
      })
        .then(() => {
          const draftPayload = draftData.draftData as Record<string, unknown> | undefined
          const draftForm = draftPayload?.form as Partial<ProfitFormData> | undefined
          if (draftForm) Object.assign(form, draftForm)
          if (draftData.currentStep !== undefined) currentStep.value = draftData.currentStep
          ElMessage.success('草稿已恢复')
        })
        .catch(async () => {
          draftDeletedFlag.value = true
          await deleteDraft(String(u.userId))
          emit('draft-deleted')
          setTimeout(() => {
            draftDeletedFlag.value = false
          }, 3000)
        })
    } catch (error) {
      console.error('加载草稿失败:', error)
    }
  }

  return { savingDraft, draftDeletedFlag, autoSaveTimer, handleManualSaveDraft, loadDraftFromDb }
}
