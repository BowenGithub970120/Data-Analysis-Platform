/**
 * inventory store
 * 管理库存分析相关的产品、库存记录和仓库数据
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { useInventoryRepository } from '@/repositories/inventory'
import type {
  Product,
  InventoryRecord,
  Warehouse,
  ProductListParams,
  ProductCreatePayload,
  WarehouseCreatePayload
} from '@/repositories/inventory'

/** Extended filters for inventory store (includes UI-only fields) */
interface InventoryStoreFilters extends ProductListParams {
  brand?: string
  warehouse_id?: string
  stock_status?: string
  date_from?: string
  date_to?: string
  sort_by?: string
  order?: 'asc' | 'desc'
}

export const useInventoryStore = defineStore('inventory', () => {
  const repo = useInventoryRepository()

  // ─── 产品列表 ───────────────────────────────────────────────────────────────
  const products = ref<Product[]>([])

  // ─── 库存记录 ───────────────────────────────────────────────────────────────
  const inventoryRecords = ref<InventoryRecord[]>([])

  // ─── 仓库列表 ───────────────────────────────────────────────────────────────
  const warehouses = ref<Warehouse[]>([])

  // ─── 加载状态 ────────────────────────────────────────────────────────────────
  const loading = ref(false)

  // ─── 分页信息 ───────────────────────────────────────────────────────────────
  const pagination = reactive({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 0
  })

  // ─── 筛选条件 ───────────────────────────────────────────────────────────────
  const filters = reactive<InventoryStoreFilters>({
    keyword: '',
    category: '',
    brand: '',
    warehouse_id: '',
    stock_status: '',
    date_from: '',
    date_to: '',
    sort_by: 'created_at',
    order: 'desc',
    page: 1,
    page_size: 20
  })

  // ─── Actions ────────────────────────────────────────────────────────────────

  /** 获取产品列表 */
  async function fetchProducts(params?: Partial<InventoryStoreFilters>) {
    loading.value = true
    try {
      const res = await repo.fetchProducts({
        page: params?.page ?? filters.page,
        page_size: params?.page_size ?? filters.page_size,
        keyword: params?.keyword ?? (filters.keyword || undefined),
        category: params?.category ?? (filters.category || undefined),
        brand: params?.brand ?? (filters.brand || undefined),
        warehouse_id: params?.warehouse_id ?? (filters.warehouse_id || undefined),
        stock_status: params?.stock_status ?? (filters.stock_status || undefined)
      } as ProductListParams)
      products.value = res.data || []
      pagination.total = res.total
      pagination.total_pages = Math.ceil(res.total / pagination.page_size)
    } catch (e) {
      console.error('[inventory] fetchProducts error:', e)
      products.value = []
    } finally {
      loading.value = false
    }
  }

  /** 获取单个产品详情 */
  async function fetchProductById(id: string | number) {
    loading.value = true
    try {
      const product = await repo.fetchProductById(id as string)
      return product
    } catch (e) {
      console.error('[inventory] fetchProductById error:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 创建产品 */
  async function createProduct(data: Partial<Product>) {
    loading.value = true
    try {
      const result = await repo.createProduct(data as ProductCreatePayload)
      await fetchProducts()
      return result
    } catch (e) {
      console.error('[inventory] createProduct error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 更新产品 */
  async function updateProduct(id: string | number, data: Partial<Product>) {
    loading.value = true
    try {
      const result = await repo.updateProduct(id as string, data as ProductCreatePayload)
      await fetchProducts()
      return result
    } catch (e) {
      console.error('[inventory] updateProduct error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 删除产品 */
  async function deleteProduct(id: string | number) {
    loading.value = true
    try {
      const result = await repo.deleteProduct(id as string)
      await fetchProducts()
      return result
    } catch (e) {
      console.error('[inventory] deleteProduct error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 获取库存记录 */
  async function fetchInventoryRecords(params?: Record<string, any>) {
    loading.value = true
    try {
      const res = await repo.fetchInventoryRecords(params)
      inventoryRecords.value = res.data || []
      pagination.total = res.total
      return res
    } catch (e) {
      console.error('[inventory] fetchInventoryRecords error:', e)
      inventoryRecords.value = []
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 更新库存 */
  async function updateInventory(productId: string | number, data: Partial<InventoryRecord>) {
    loading.value = true
    try {
      const result = await repo.updateInventory(productId as string, data as any)
      await fetchInventoryRecords()
      return result
    } catch (e) {
      console.error('[inventory] updateInventory error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 获取仓库列表 */
  async function fetchWarehouses(params?: Record<string, any>) {
    loading.value = true
    try {
      const res = await repo.fetchWarehouses()
      warehouses.value = res || []
      return res
    } catch (e) {
      console.error('[inventory] fetchWarehouses error:', e)
      warehouses.value = []
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 创建仓库 */
  async function createWarehouse(data: Partial<Warehouse>) {
    loading.value = true
    try {
      const result = await repo.createWarehouse(data as WarehouseCreatePayload)
      await fetchWarehouses()
      return result
    } catch (e) {
      console.error('[inventory] createWarehouse error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 更新仓库 */
  async function updateWarehouse(id: string | number, data: Partial<Warehouse>) {
    loading.value = true
    try {
      const result = await repo.updateWarehouse(id as string, data as WarehouseCreatePayload)
      await fetchWarehouses()
      return result
    } catch (e) {
      console.error('[inventory] updateWarehouse error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 删除仓库 */
  async function deleteWarehouse(id: string | number) {
    loading.value = true
    try {
      const result = await repo.deleteWarehouse(id as string)
      await fetchWarehouses()
      return result
    } catch (e) {
      console.error('[inventory] deleteWarehouse error:', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 重置筛选条件 */
  function resetFilters() {
    filters.keyword = ''
    filters.category = ''
    filters.brand = ''
    filters.warehouse_id = ''
    filters.stock_status = ''
    filters.date_from = ''
    filters.date_to = ''
    filters.sort_by = 'created_at'
    filters.order = 'desc'
    filters.page = 1
    filters.page_size = 20
    pagination.page = 1
    pagination.page_size = 20
  }

  /** 重置 store 状态 */
  function reset() {
    products.value = []
    inventoryRecords.value = []
    warehouses.value = []
    loading.value = false
    pagination.page = 1
    pagination.page_size = 20
    pagination.total = 0
    pagination.total_pages = 0
    resetFilters()
  }

  return {
    // state
    products,
    inventoryRecords,
    warehouses,
    loading,
    pagination,
    filters,
    // actions
    fetchProducts,
    fetchProductById,
    createProduct,
    updateProduct,
    deleteProduct,
    fetchInventoryRecords,
    updateInventory,
    fetchWarehouses,
    createWarehouse,
    updateWarehouse,
    deleteWarehouse,
    resetFilters,
    reset
  }
})
