import { watch } from 'vue'
import { DEFAULT_SETTLEMENT_DAYS } from '../utils/constants'
import type { ProfitFormData } from '../utils/types'

export function useProfitFormSettlement(form: ProfitFormData) {
  const calculateSettlementDate = () => {
    let lastPaymentDate: Date | null = null
    for (const payment of form.payments) {
      if (payment.time) {
        const d = new Date(payment.time)
        if (!lastPaymentDate || d > lastPaymentDate) lastPaymentDate = d
      }
    }
    if (lastPaymentDate && !form.settlement.date) {
      const sd = new Date(lastPaymentDate)
      sd.setDate(sd.getDate() + DEFAULT_SETTLEMENT_DAYS)
      form.settlement.date = sd
    }
  }

  watch(() => form.payments, calculateSettlementDate, { deep: true })

  return { calculateSettlementDate }
}
