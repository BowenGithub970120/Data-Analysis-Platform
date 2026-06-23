/**
 * Inventory (库存分析) API module
 * 对接后端 /api/v1/inventory/* 路由
 */
import { createApi } from '@/utils/http/api-base'

const { req } = createApi('/api/v1/inventory')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface Product {
  id: string
  name: string
  sku: string
  category: string
  unit: string
  price: number
  cost: number
  description: string
  created_at: string
  updated_at: string
}

export interface InventoryRecord {
  id: string
  product_id: string
  product_name?: string
  warehouse_id: string
  warehouse_name?: string
  quantity: number
  min_quantity: number
  max_quantity: number
  location: string
  batch_no: string
  expiry_date: string
  created_at: string
  updated_at: string
}

export interface Warehouse {
  id: string
  name: string
  code: string
  location: string
  capacity: number
  manager: string
  phone: string
  status: 'active' | 'inactive'
  created_at: string
  updated_at: string
}

export interface PaginationParams {
  page?: number
  page_size?: number
  keyword?: string
}

/** Alias for PaginationParams used by inventory store */
export type PaginationInfo = PaginationParams

/** Alias for ProductListParams used by inventory store */
export type ProductFilters = ProductListParams

export interface ProductListParams extends PaginationParams {
  category?: string
  status?: string
}

export interface InventoryListParams extends PaginationParams {
  product_id?: string
  warehouse_id?: string
  low_stock?: boolean
}

export interface ProductCreatePayload {
  name: string
  sku?: string
  category?: string
  unit?: string
  price?: number
  cost?: number
  description?: string
}

export interface InventoryUpdatePayload {
  quantity?: number
  min_quantity?: number
  max_quantity?: number
  location?: string
  batch_no?: string
  expiry_date?: string
}

export interface WarehouseCreatePayload {
  name: string
  code?: string
  location?: string
  capacity?: number
  manager?: string
  phone?: string
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const inventoryApi = {
  // ── 产品管理 ─────────────────────────────────────────────────────────────

  /** 获取产品列表 */
  fetchProducts(params?: ProductListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: Product[]; total: number }>(qs ? `/products?${qs}` : '/products')
  },

  /** 获取单个产品 */
  fetchProductById(id: string) {
    return req<Product>(`/products/${id}`)
  },

  /** 创建产品 */
  createProduct(payload: ProductCreatePayload) {
    return req<Product>('/products', { method: 'POST', body: payload })
  },

  /** 更新产品 */
  updateProduct(id: string, payload: Partial<ProductCreatePayload>) {
    return req<Product>(`/products/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除产品 */
  deleteProduct(id: string) {
    return req<{ deleted: boolean; id: string }>(`/products/${id}`, { method: 'DELETE' })
  },

  // ── 库存记录管理 ─────────────────────────────────────────────────────────

  /** 获取库存记录列表 */
  fetchInventoryRecords(params?: InventoryListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: InventoryRecord[]; total: number }>(qs ? `/records?${qs}` : '/records')
  },

  /** 更新库存 */
  updateInventory(id: string, payload: InventoryUpdatePayload) {
    return req<InventoryRecord>(`/records/${id}`, { method: 'PUT', body: payload })
  },

  /** 获取低库存预警 */
  fetchLowStockAlerts(warehouseId?: string) {
    const qs = warehouseId ? `?warehouse_id=${warehouseId}` : ''
    return req<{ data: InventoryRecord[]; total: number }>(`/records/low-stock${qs}`)
  },

  // ── 仓库管理 ─────────────────────────────────────────────────────────────

  /** 获取仓库列表 */
  fetchWarehouses() {
    return req<Warehouse[]>('/warehouses')
  },

  /** 获取单个仓库 */
  fetchWarehouseById(id: string) {
    return req<Warehouse>(`/warehouses/${id}`)
  },

  /** 创建仓库 */
  createWarehouse(payload: WarehouseCreatePayload) {
    return req<Warehouse>('/warehouses', { method: 'POST', body: payload })
  },

  /** 更新仓库 */
  updateWarehouse(id: string, payload: Partial<WarehouseCreatePayload>) {
    return req<Warehouse>(`/warehouses/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除仓库 */
  deleteWarehouse(id: string) {
    return req<{ deleted: boolean; id: string }>(`/warehouses/${id}`, { method: 'DELETE' })
  },

  // ── 统计报表 ─────────────────────────────────────────────────────────────

  /** 获取库存统计 */
  fetchInventoryStats(warehouseId?: string) {
    const qs = warehouseId ? `?warehouse_id=${warehouseId}` : ''
    return req<{
      total_products: number
      total_quantity: number
      low_stock_count: number
      total_value: number
    }>(`/stats${qs}`)
  }
}

// Named exports for store imports
export const {
  fetchProducts,
  fetchProductById,
  createProduct,
  updateProduct,
  deleteProduct,
  fetchInventoryRecords,
  updateInventory,
  fetchLowStockAlerts,
  fetchWarehouses,
  fetchWarehouseById,
  createWarehouse,
  updateWarehouse,
  deleteWarehouse,
  fetchInventoryStats
} = inventoryApi

export default inventoryApi
