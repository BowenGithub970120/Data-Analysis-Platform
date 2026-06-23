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
      } catch (error: unknown) {
        console.error('[quant-exchange->fetchAccounts] error:', error)
        accounts.value = []
      } finally {
        loading.value = false
      }
    }

    async function addAccount(data: Record<string, unknown>) {
      loading.value = true
      try {
        await repo.createAccount(data)
        await fetchAccounts()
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
      } catch (error: unknown) {
        console.error('[quant-exchange->fetchPositions] error:', error)
        positions.value[accountId] = []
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
