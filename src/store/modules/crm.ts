/**
 * crm store
 * 管理客户、联系人、客户分类状态
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { useCrmRepository } from '@/repositories/crm'
import type { Customer, Contact, CustomerCategory } from '@/repositories/crm'

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export type { Customer, Contact, CustomerCategory }

export interface PaginationInfo {
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface CustomerFilters {
  keyword: string
  category_id: string
  sort_by: string
  order: 'asc' | 'desc'
  page: number
  page_size: number
}

export interface ContactFilters {
  keyword: string
  customer_id: string
  sort_by: string
  order: 'asc' | 'desc'
  page: number
  page_size: number
}

// ─── Store 定义 ────────────────────────────────────────────────────────────

export const useCrmStore = defineStore('crm', () => {
  const repo = useCrmRepository()

  // ─── 客户列表 ───────────────────────────────────────────────────────────
  const customers = ref<Customer[]>([])

  // ─── 联系人列表 ───────────────────────────────────────────────────────────
  const contacts = ref<Contact[]>([])

  // ─── 客户分类 ────────────────────────────────────────────────────────────
  const categories = ref<CustomerCategory[]>([])

  // ─── 加载状态 ────────────────────────────────────────────────────────────
  const loading = ref(false)

  // ─── 分页信息 ────────────────────────────────────────────────────────────
  const pagination = reactive<PaginationInfo>({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 0
  })

  // ─── 客户筛选条件 ────────────────────────────────────────────────────────
  const filters = reactive<CustomerFilters>({
    keyword: '',
    category_id: '',
    sort_by: 'created_at',
    order: 'desc',
    page: 1,
    page_size: 20
  })

  // ─── 联系人筛选条件 ──────────────────────────────────────────────────────
  const contactFilters = reactive<ContactFilters>({
    keyword: '',
    customer_id: '',
    sort_by: 'created_at',
    order: 'desc',
    page: 1,
    page_size: 20
  })

  // ─── Actions ──────────────────────────────────────────────────────────────

  /** 获取客户列表 */
  async function fetchCustomers(params?: Partial<CustomerFilters>) {
    loading.value = true
    try {
      const queryParams = { ...filters, ...params }
      const res = await repo.fetchCustomers(queryParams)
      customers.value = res.data || []
      if (res.total !== undefined) {
        pagination.total = res.total
        pagination.total_pages = Math.ceil(res.total / pagination.page_size)
      }
    } catch (e) {
      console.error('[crm] fetchCustomers error:', e)
      customers.value = []
    } finally {
      loading.value = false
    }
  }

  /** 获取单个客户详情 */
  async function fetchCustomerById(id: string): Promise<Customer | null> {
    loading.value = true
    try {
      const res = await repo.fetchCustomerById(id)
      return res || null
    } catch (e) {
      console.error('[crm] fetchCustomerById error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 创建客户 */
  async function createCustomer(data: Partial<Customer>): Promise<Customer | null> {
    loading.value = true
    try {
      const res = await repo.createCustomer(
        data as import('@/repositories/crm').CustomerCreatePayload
      )
      const newCustomer = res || null
      if (newCustomer) customers.value.unshift(newCustomer)
      return newCustomer
    } catch (e) {
      console.error('[crm] createCustomer error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 更新客户 */
  async function updateCustomer(id: string, data: Partial<Customer>): Promise<Customer | null> {
    loading.value = true
    try {
      const res = await repo.updateCustomer(
        id,
        data as import('@/repositories/crm').CustomerCreatePayload
      )
      const updatedCustomer = res || null
      const index = customers.value.findIndex((c) => c.id === id)
      if (index !== -1) {
        customers.value[index] = updatedCustomer
      }
      return updatedCustomer
    } catch (e) {
      console.error('[crm] updateCustomer error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 删除客户 */
  async function deleteCustomer(id: string): Promise<boolean> {
    loading.value = true
    try {
      await repo.deleteCustomer(id)
      customers.value = customers.value.filter((c) => c.id !== id)
      return true
    } catch (e) {
      console.error('[crm] deleteCustomer error:', e)
      return false
    } finally {
      loading.value = false
    }
  }

  /** 获取联系人列表 */
  async function fetchContacts(params?: Partial<ContactFilters>) {
    loading.value = true
    try {
      const queryParams = { ...contactFilters, ...params }
      const res = await repo.fetchContacts(queryParams)
      contacts.value = res.data || []
      if (res.total !== undefined) {
        pagination.total = res.total
        pagination.total_pages = Math.ceil(res.total / pagination.page_size)
      }
    } catch (e) {
      console.error('[crm] fetchContacts error:', e)
      contacts.value = []
    } finally {
      loading.value = false
    }
  }

  /** 获取单个联系人详情 */
  async function fetchContactById(id: string): Promise<Contact | null> {
    loading.value = true
    try {
      const res = await repo.fetchContactById(id)
      return res
    } catch (e) {
      console.error('[crm] fetchContactById error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 创建联系人 */
  async function createContact(data: Partial<Contact>): Promise<Contact | null> {
    loading.value = true
    try {
      const res = await repo.createContact(
        data as import('@/repositories/crm').ContactCreatePayload
      )
      const newContact = res
      contacts.value.unshift(newContact)
      return newContact
    } catch (e) {
      console.error('[crm] createContact error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 更新联系人 */
  async function updateContact(id: string, data: Partial<Contact>): Promise<Contact | null> {
    loading.value = true
    try {
      const res = await repo.updateContact(
        id,
        data as import('@/repositories/crm').ContactCreatePayload
      )
      const updatedContact = res
      const index = contacts.value.findIndex((c) => c.id === id)
      if (index !== -1) {
        contacts.value[index] = updatedContact
      }
      return updatedContact
    } catch (e) {
      console.error('[crm] updateContact error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 删除联系人 */
  async function deleteContact(id: string): Promise<boolean> {
    loading.value = true
    try {
      await repo.deleteContact(id)
      contacts.value = contacts.value.filter((c) => c.id !== id)
      return true
    } catch (e) {
      console.error('[crm] deleteContact error:', e)
      return false
    } finally {
      loading.value = false
    }
  }

  /** 获取客户分类 */
  async function fetchCategories() {
    loading.value = true
    try {
      const res = await repo.fetchCategories()
      categories.value = res || []
    } catch (e) {
      console.error('[crm] fetchCategories error:', e)
      categories.value = []
    } finally {
      loading.value = false
    }
  }

  /** 创建分类 */
  async function createCategory(data: {
    name: string
    description?: string
  }): Promise<CustomerCategory | null> {
    loading.value = true
    try {
      const res = await repo.createCategory(data)
      const newCategory = res
      categories.value.unshift(newCategory)
      return newCategory
    } catch (e) {
      console.error('[crm] createCategory error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 更新分类 */
  async function updateCategory(
    id: string,
    data: { name: string; description?: string }
  ): Promise<CustomerCategory | null> {
    loading.value = true
    try {
      const res = await repo.updateCategory(id, data)
      const updatedCategory = res
      const index = categories.value.findIndex((c) => c.id === id)
      if (index !== -1) {
        categories.value[index] = updatedCategory
      }
      return updatedCategory
    } catch (e) {
      console.error('[crm] updateCategory error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 删除分类 */
  async function deleteCategory(id: string): Promise<boolean> {
    loading.value = true
    try {
      await repo.deleteCategory(id)
      categories.value = categories.value.filter((c) => c.id !== id)
      return true
    } catch (e) {
      console.error('[crm] deleteCategory error:', e)
      return false
    } finally {
      loading.value = false
    }
  }

  /** 重置客户筛选条件 */
  function resetFilters() {
    Object.assign(filters, {
      keyword: '',
      category_id: '',
      sort_by: 'created_at',
      order: 'desc',
      page: 1,
      page_size: 20
    })
  }

  /** 重置联系人筛选条件 */
  function resetContactFilters() {
    Object.assign(contactFilters, {
      keyword: '',
      customer_id: '',
      sort_by: 'created_at',
      order: 'desc',
      page: 1,
      page_size: 20
    })
  }

  /** 重置所有状态 */
  function reset() {
    customers.value = []
    contacts.value = []
    loading.value = false
    Object.assign(pagination, {
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0
    })
    resetFilters()
    resetContactFilters()
  }

  // ─── 返回所有 state 和 actions ──────────────────────────────────────────
  return {
    // state
    customers,
    contacts,
    categories,
    loading,
    pagination,
    filters,
    contactFilters,

    // actions
    fetchCustomers,
    fetchCustomerById,
    createCustomer,
    updateCustomer,
    deleteCustomer,
    fetchContacts,
    fetchContactById,
    createContact,
    updateContact,
    deleteContact,
    fetchCategories,
    createCategory,
    updateCategory,
    deleteCategory,
    resetFilters,
    resetContactFilters,
    reset
  }
})
