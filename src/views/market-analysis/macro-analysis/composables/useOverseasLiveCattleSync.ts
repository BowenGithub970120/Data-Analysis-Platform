import { ref } from 'vue'

/**
 * 共享同步标记
 * ── CEPEA / CME 两个独立 composable 通过同一个 tick 感知对方上传完成
 * 原理：任一上传完成后 notifyUploadComplete() 递增 tick，两边 watch tick 自动 refresh
 */
const uploadTick = ref(0)

export function useOverseasLiveCattleSync() {
  function notifyUploadComplete() {
    uploadTick.value++
  }

  return { uploadTick, notifyUploadComplete }
}
