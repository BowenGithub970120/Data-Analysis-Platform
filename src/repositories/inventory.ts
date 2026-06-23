/**
 * Inventory Repository — 库存分析领域数据访问层
 * 封装 @/api/inventory 调用，解耦 Store 与 API 直连
 */
import {
  fetchProducts as apiFetchProducts,
  fetchProductById as apiFetchProductById,
  createProduct as apiCreateProduct,
  updateProduct as apiUpdateProduct,
  deleteProduct as apiDeleteProduct,
  fetchInventoryRecords as apiFetchInventoryRecords,
  updateInventory as apiUpdateInventory,
  fetchWarehouses as apiFetchWarehouses,
  createWarehouse as apiCreateWarehouse,
  updateWarehouse as apiUpdateWarehouse,
  deleteWarehouse as apiDeleteWarehouse
} from '@/api/inventory'
import type {
  Product,
  InventoryRecord,
  Warehouse,
  ProductListParams,
  ProductCreatePayload,
  InventoryUpdatePayload,
  WarehouseCreatePayload
} from '@/api/inventory'

export type {
  Product,
  InventoryRecord,
  Warehouse,
  ProductListParams,
  ProductCreatePayload,
  WarehouseCreatePayload
}

export class InventoryRepository {
  /** 获取产品列表 */
  async fetchProducts(params?: ProductListParams) {
    return await apiFetchProducts(params)
  }

  /** 获取单个产品详情 */
  async fetchProductById(id: string) {
    return await apiFetchProductById(id)
  }

  /** 创建产品 */
  async createProduct(payload: ProductCreatePayload) {
    return await apiCreateProduct(payload)
  }

  /** 更新产品 */
  async updateProduct(id: string, payload: Partial<ProductCreatePayload>) {
    return await apiUpdateProduct(id, payload)
  }

  /** 删除产品 */
  async deleteProduct(id: string) {
    return await apiDeleteProduct(id)
  }

  /** 获取库存记录 */
  async fetchInventoryRecords(params?: Record<string, any>) {
    return await apiFetchInventoryRecords(params)
  }

  /** 更新库存 */
  async updateInventory(id: string, payload: InventoryUpdatePayload) {
    return await apiUpdateInventory(id, payload)
  }

  /** 获取仓库列表 */
  async fetchWarehouses() {
    return await apiFetchWarehouses()
  }

  /** 创建仓库 */
  async createWarehouse(payload: WarehouseCreatePayload) {
    return await apiCreateWarehouse(payload)
  }

  /** 更新仓库 */
  async updateWarehouse(id: string, payload: Partial<WarehouseCreatePayload>) {
    return await apiUpdateWarehouse(id, payload)
  }

  /** 删除仓库 */
  async deleteWarehouse(id: string) {
    return await apiDeleteWarehouse(id)
  }
}

let _instance: InventoryRepository | null = null
export const useInventoryRepository = () => {
  if (!_instance) _instance = new InventoryRepository()
  return _instance
}
