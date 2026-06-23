/**
 * CRM Repository — 客户关系管理领域数据访问层
 * 封装 @/api/crm 调用，解耦 Store 与 API 直连
 */
import {
  fetchCustomers as apiFetchCustomers,
  fetchCustomerById as apiFetchCustomerById,
  createCustomer as apiCreateCustomer,
  updateCustomer as apiUpdateCustomer,
  deleteCustomer as apiDeleteCustomer,
  fetchContacts as apiFetchContacts,
  fetchContactById as apiFetchContactById,
  createContact as apiCreateContact,
  updateContact as apiUpdateContact,
  deleteContact as apiDeleteContact,
  fetchCategories as apiFetchCategories,
  createCategory as apiCreateCategory,
  updateCategory as apiUpdateCategory,
  deleteCategory as apiDeleteCategory
} from '@/api/crm'
import type {
  CustomerListParams,
  CustomerCreatePayload,
  ContactListParams,
  ContactCreatePayload,
  CategoryCreatePayload,
  Customer,
  Contact,
  CustomerCategory
} from '@/api/crm'

export type {
  Customer,
  Contact,
  CustomerCategory,
  CustomerCreatePayload,
  ContactCreatePayload,
  CategoryCreatePayload
}

export class CrmRepository {
  /** 获取客户列表 */
  async fetchCustomers(params?: CustomerListParams) {
    return await apiFetchCustomers(params)
  }

  /** 获取单个客户详情 */
  async fetchCustomerById(id: string) {
    return await apiFetchCustomerById(id)
  }

  /** 创建客户 */
  async createCustomer(payload: CustomerCreatePayload) {
    return await apiCreateCustomer(payload)
  }

  /** 更新客户 */
  async updateCustomer(id: string, payload: Partial<CustomerCreatePayload>) {
    return await apiUpdateCustomer(id, payload)
  }

  /** 删除客户 */
  async deleteCustomer(id: string) {
    return await apiDeleteCustomer(id)
  }

  /** 获取联系人列表 */
  async fetchContacts(params?: ContactListParams) {
    return await apiFetchContacts(params)
  }

  /** 获取单个联系人详情 */
  async fetchContactById(id: string) {
    return await apiFetchContactById(id)
  }

  /** 创建联系人 */
  async createContact(payload: ContactCreatePayload) {
    return await apiCreateContact(payload)
  }

  /** 更新联系人 */
  async updateContact(id: string, payload: Partial<ContactCreatePayload>) {
    return await apiUpdateContact(id, payload)
  }

  /** 删除联系人 */
  async deleteContact(id: string) {
    return await apiDeleteContact(id)
  }

  /** 获取客户分类列表 */
  async fetchCategories() {
    return await apiFetchCategories()
  }

  /** 创建分类 */
  async createCategory(payload: CategoryCreatePayload) {
    return await apiCreateCategory(payload)
  }

  /** 更新分类 */
  async updateCategory(id: string, payload: Partial<CategoryCreatePayload>) {
    return await apiUpdateCategory(id, payload)
  }

  /** 删除分类 */
  async deleteCategory(id: string) {
    return await apiDeleteCategory(id)
  }
}

let _instance: CrmRepository | null = null
export const useCrmRepository = () => {
  if (!_instance) _instance = new CrmRepository()
  return _instance
}
