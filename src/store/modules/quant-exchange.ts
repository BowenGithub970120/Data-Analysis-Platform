/**
 * 交易所对接 Store — 管理交易所账户、持仓、连接状态
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useQuantExchangeRepository } from '@/repositories/quant-exchange'
import { ElMessage } from '@/utils/element'

export const useQuantExchangeStore = defineStore(
  'quantExchange',
  () => {
    const repo = useQuantExchangeRepository()
    const accounts = ref<Record<string, unknown>[]>([])
    const positions = ref<Record<string, Record<string, unknown>[]>>({})
    const loading = ref(false)

    async function fetchAccounts() {
      loading.value = true
      try {
        accounts.value = await repo.listAccounts()
      } catch (e: unknown) {
        // 不再静默吞错：账户列表拉不到 ≠ "没有账户"（ADR-056 前端同步）
        accounts.value = []
        ElMessage.warning(`账户列表加载失败：${e instanceof Error ? e.message : '未知错误'}`)
      } finally {
        loading.value = false
      }
    }

    async function addAccount(data: Record<string, unknown>) {
      loading.value = true
      try {
        await repo.createAccount(data)
        await fetchAccounts()
      } catch (e: unknown) {
        ElMessage.error(`添加账户失败：${e instanceof Error ? e.message : '未知错误'}`)
        throw e
      } finally {
        loading.value = false
      }
    }

    async function removeAccount(id: string) {
      loading.value = true
      try {
        await repo.deleteAccount(id)
        accounts.value = accounts.value.filter((a) => a.id !== id)
      } finally {
        loading.value = false
      }
    }

    async function testConnection(id: string) {
      try {
        const result = await repo.testConnection(id)
        ElMessage.success('连接测试成功')
        return result
      } catch (e: unknown) {
        ElMessage.error(`连接测试失败：${e instanceof Error ? e.message : '未知错误'}`)
        return null
      }
    }

    async function fetchPositions(accountId: string) {
      try {
        positions.value[accountId] = await repo.getPositions(accountId)
      } catch (e: unknown) {
        positions.value[accountId] = []
        ElMessage.warning(`持仓加载失败：${e instanceof Error ? e.message : '未知错误'}`)
      }
    }

    return {
      accounts,
      positions,
      loading,
      fetchAccounts,
      addAccount,
      removeAccount,
      testConnection,
      fetchPositions
    }
  },
  {
    persist: {
      pick: ['accounts']
    }
  }
)
