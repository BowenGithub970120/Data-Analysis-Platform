import { watch, onUnmounted } from 'vue'
import type { ProfitFormData } from '../utils/types'

export function useProfitFormKeyboard(
  visible: () => boolean,
  currentStep: () => number,
  stepsLength: number,
  nextStep: () => void,
  prevStep: () => void,
  handleSubmit: () => void,
  handleCancel: () => void,
  currentUser: () =>
    | { userId: string | number; userEmail: string }
    | { userId: null; userEmail: null },
  handleManualSaveDraft: () => Promise<void>
) {
  const handleKeydown = (e: KeyboardEvent) => {
    if (!visible()) return
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      if (currentStep() === stepsLength - 1) handleSubmit()
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
      e.preventDefault()
      handleManualSaveDraft()
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 'ArrowLeft') {
      e.preventDefault()
      prevStep()
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 'ArrowRight') {
      e.preventDefault()
      nextStep()
    }
    if (e.key === 'Escape') {
      e.preventDefault()
      handleCancel()
    }
  }

  watch(
    () => visible(),
    (v) => {
      if (v) document.addEventListener('keydown', handleKeydown)
      else document.removeEventListener('keydown', handleKeydown)
    }
  )

  onUnmounted(() => {
    document.removeEventListener('keydown', handleKeydown)
  })
}
