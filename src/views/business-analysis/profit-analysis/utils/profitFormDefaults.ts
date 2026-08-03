import type { ProfitFormData } from './types'

export function createDefaultForm(): ProfitFormData {
  return {
    goods: { factoryNumber: '', category: '', warehouseDate: null, arrivalDate: null },
    supplier: { country: '' },
    customs: { clearanceFee: null, lateFee: null },
    purchase: { contractWeight: null, unitPrice: null },
    payments: [
      {
        time: null,
        ratio: null,
        exchangeRate: 1,
        bank: '',
        otherFees: null,
        useDiscountSpread: false,
        handlingFeePaid: true,
        telegramFeePaid: true
      }
    ],
    tax: { paymentDate: null, stampPurchasePaid: false, stampSalesPaid: false },
    warehouse: { unitPrice: null, inOutFee: null, paymentDate: null },
    settlement: { date: null, fundAssessmentRate: null },
    sales: {
      businessMode: 'self',
      unitPrice: null,
      category: '牛产品',
      origin: '',
      factoryCode: '',
      productName: '',
      customerName: '',
      clientServiceFeeRate: null,
      serviceFeeIncludes: ['customsFees', 'constructionTax', 'warehouse', 'bankFees', 'stampTax'],
      clientOtherFees: null,
      clientWarehouseUnitPrice: null,
      clientInOutFee: null,
      receipts: [{ depositRatio: null, depositExchangeRate: 1, depositDate: null, depositBank: '' }]
    },
    other: { remarks: '' }
  }
}

export const formRules = {
  'goods.factoryNumber': [{ required: true, message: '请输入厂号', trigger: 'blur' }],
  'goods.category': [{ required: true, message: '请选择品类', trigger: 'change' }],
  'supplier.country': [{ required: true, message: '请选择来源国家', trigger: 'change' }],
  'goods.arrivalDate': [{ required: true, message: '请选择预计到港日期', trigger: 'change' }],
  'purchase.contractWeight': [{ required: true, message: '请输入合同重量', trigger: 'blur' }],
  'purchase.unitPrice': [{ required: true, message: '请输入采购单价', trigger: 'blur' }],
  'goods.warehouseDate': [{ required: true, message: '请选择入库日期', trigger: 'change' }],
  'settlement.date': [{ required: true, message: '请选择结算日期', trigger: 'change' }],
  'settlement.fundAssessmentRate': [
    { required: true, message: '请输入资金考核费率', trigger: 'blur' }
  ]
}
