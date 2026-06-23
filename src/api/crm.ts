/**
 * CRM (客户管理) API module
 * 对接后端 /api/crm/* 路由
 */
import { createApi } from '@/utils/http/api-base'

const { req } = createApi('/api/v1/crm')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface Customer {
  id: string
  name: string
  category_id: string
  category_name?: string
  contact_person: string
  phone: string
  email: string
  address: string
  remarks: string
  created_at: string
  updated_at: string
}

export interface Contact {
  id: string
  customer_id: string
  customer_name?: string
  name: string
  position: string
  phone: string
  email: string
  wechat: string
  remarks: string
  is_primary: boolean
  created_at: string
  updated_at: string
}

export interface CustomerCategory {
  id: string
  name: string
  description: string
  created_at: string
}

export interface PaginationParams {
  page?: number
  page_size?: number
  keyword?: string
}

export interface CustomerListParams extends PaginationParams {
  category_id?: string
  status?: string
}

export interface ContactListParams extends PaginationParams {
  customer_id?: string
}

export interface CustomerCreatePayload {
  name: string
  category_id?: string
  contact_person?: string
  phone?: string
  email?: string
  address?: string
  remarks?: string
}

export interface ContactCreatePayload {
  customer_id: string
  name: string
  position?: string
  phone?: string
  email?: string
  wechat?: string
  remarks?: string
  is_primary?: boolean
}

export interface CategoryCreatePayload {
  name: string
  description?: string
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const crmApi = {
  // ── 客户管理 ─────────────────────────────────────────────────────────────

  /** 获取客户列表 */
  fetchCustomers(params?: CustomerListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: Customer[]; total: number }>(qs ? `/customers?${qs}` : '/customers')
  },

  /** 获取单个客户 */
  fetchCustomerById(id: string) {
    return req<Customer>(`/customers/${id}`)
  },

  /** 创建客户 */
  createCustomer(payload: CustomerCreatePayload) {
    return req<Customer>('/customers', { method: 'POST', body: payload })
  },

  /** 更新客户 */
  updateCustomer(id: string, payload: Partial<CustomerCreatePayload>) {
    return req<Customer>(`/customers/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除客户 */
  deleteCustomer(id: string) {
    return req<{ deleted: boolean; id: string }>(`/customers/${id}`, { method: 'DELETE' })
  },

  // ── 联系人管理 ───────────────────────────────────────────────────────────

  /** 获取联系人列表 */
  fetchContacts(params?: ContactListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: Contact[]; total: number }>(qs ? `/contacts?${qs}` : '/contacts')
  },

  /** 获取单个联系人 */
  fetchContactById(id: string) {
    return req<Contact>(`/contacts/${id}`)
  },

  /** 创建联系人 */
  createContact(payload: ContactCreatePayload) {
    return req<Contact>('/contacts', { method: 'POST', body: payload })
  },

  /** 更新联系人 */
  updateContact(id: string, payload: Partial<ContactCreatePayload>) {
    return req<Contact>(`/contacts/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除联系人 */
  deleteContact(id: string) {
    return req<{ deleted: boolean; id: string }>(`/contacts/${id}`, { method: 'DELETE' })
  },

  // ── 客户分类管理 ─────────────────────────────────────────────────────────

  /** 获取客户分类列表 */
  fetchCategories() {
    return req<CustomerCategory[]>('/categories')
  },

  /** 创建分类 */
  createCategory(payload: CategoryCreatePayload) {
    return req<CustomerCategory>('/categories', { method: 'POST', body: payload })
  },

  /** 更新分类 */
  updateCategory(id: string, payload: Partial<CategoryCreatePayload>) {
    return req<CustomerCategory>(`/categories/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除分类 */
  deleteCategory(id: string) {
    return req<{ deleted: boolean; id: string }>(`/categories/${id}`, { method: 'DELETE' })
  },

  // ── Getter 别名（兼容 store 导入）───────────────────────────────────────

  getCustomers(params?: CustomerListParams) {
    return this.fetchCustomers(params)
  },

  getCustomerById(id: string) {
    return this.fetchCustomerById(id)
  },

  getContacts(params?: ContactListParams) {
    return this.fetchContacts(params)
  },

  getContactById(id: string) {
    return this.fetchContactById(id)
  },

  getCategories() {
    return this.fetchCategories()
  }
}

// Named exports for store imports
export const {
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
  deleteCategory
} = crmApi

export default crmApi
