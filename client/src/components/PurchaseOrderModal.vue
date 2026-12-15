<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ mode === 'view' ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}
            </h3>
            <button class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <!-- Backlog item context (shown in both modes) -->
            <div class="item-context">
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.orderId') }}</div>
                <div class="info-value mono">{{ backlogItem.order_id }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.sku') }}</div>
                <div class="info-value mono">{{ backlogItem.item_sku }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.itemName') }}</div>
                <div class="info-value">{{ translateProductName(backlogItem.item_name) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.shortfall') }}</div>
                <div class="info-value shortfall">{{ shortfall }} {{ t('purchaseOrder.units') }}</div>
              </div>
            </div>

            <!-- Create mode -->
            <form v-if="mode === 'create'" class="po-form" novalidate @submit.prevent="submit">
              <div class="form-grid">
                <div class="form-field full">
                  <label class="field-label" for="po-supplier">{{ t('purchaseOrder.supplierName') }}</label>
                  <input
                    id="po-supplier"
                    v-model="form.supplier_name"
                    type="text"
                    class="field-input"
                    :class="{ invalid: errors.supplier_name }"
                    :placeholder="t('purchaseOrder.supplierPlaceholder')"
                    :disabled="submitting"
                  />
                  <div v-if="errors.supplier_name" class="field-error">{{ errors.supplier_name }}</div>
                </div>

                <div class="form-field">
                  <label class="field-label" for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                  <input
                    id="po-quantity"
                    v-model.number="form.quantity"
                    type="number"
                    min="1"
                    step="1"
                    class="field-input"
                    :class="{ invalid: errors.quantity }"
                    :disabled="submitting"
                  />
                  <div v-if="errors.quantity" class="field-error">{{ errors.quantity }}</div>
                </div>

                <div class="form-field">
                  <label class="field-label" for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                  <input
                    id="po-unit-cost"
                    v-model.number="form.unit_cost"
                    type="number"
                    min="0.01"
                    step="0.01"
                    class="field-input"
                    :class="{ invalid: errors.unit_cost }"
                    :disabled="submitting"
                  />
                  <div v-if="errors.unit_cost" class="field-error">{{ errors.unit_cost }}</div>
                </div>

                <div class="form-field">
                  <label class="field-label" for="po-delivery">{{ t('purchaseOrder.expectedDelivery') }}</label>
                  <input
                    id="po-delivery"
                    v-model="form.expected_delivery_date"
                    type="date"
                    class="field-input"
                    :class="{ invalid: errors.expected_delivery_date }"
                    :min="todayString"
                    :disabled="submitting"
                  />
                  <div v-if="errors.expected_delivery_date" class="field-error">{{ errors.expected_delivery_date }}</div>
                </div>

                <div class="form-field total-field">
                  <div class="field-label">{{ t('purchaseOrder.totalCost') }}</div>
                  <div class="total-value">{{ totalDisplay }}</div>
                </div>

                <div class="form-field full">
                  <label class="field-label" for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                  <textarea
                    id="po-notes"
                    v-model="form.notes"
                    rows="3"
                    class="field-input"
                    :placeholder="t('purchaseOrder.notesPlaceholder')"
                    :disabled="submitting"
                  ></textarea>
                </div>
              </div>

              <div v-if="submitError" class="alert-error">{{ submitError }}</div>
            </form>

            <!-- View mode -->
            <div v-else>
              <div v-if="loading" class="state-message">{{ t('common.loading') }}</div>
              <div v-else-if="loadError" class="alert-error">{{ loadError }}</div>
              <div v-else-if="purchaseOrder" class="po-details">
                <div class="po-details-header">
                  <div>
                    <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                    <div class="info-value mono">{{ purchaseOrder.id }}</div>
                  </div>
                  <span class="status-badge" :class="statusClass">{{ statusLabel }}</span>
                </div>

                <div class="info-grid">
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.supplierName') }}</div>
                    <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                    <div class="info-value">{{ purchaseOrder.quantity }} {{ t('purchaseOrder.units') }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                    <div class="info-value">{{ formatUnitCost(purchaseOrder.unit_cost) }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.totalCost') }}</div>
                    <div class="info-value strong">
                      {{ formatTotal(purchaseOrder.quantity * purchaseOrder.unit_cost) }}
                    </div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                    <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                    <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                  </div>
                </div>

                <div v-if="purchaseOrder.notes" class="notes-block">
                  <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                  <p class="notes-text">{{ purchaseOrder.notes }}</p>
                </div>
              </div>
            </div>
          </div>

          <div class="modal-footer">
            <template v-if="mode === 'create'">
              <button class="btn-secondary" type="button" :disabled="submitting" @click="close">
                {{ t('common.cancel') }}
              </button>
              <button class="btn-primary" type="button" :disabled="submitting" @click="submit">
                {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
              </button>
            </template>
            <button v-else class="btn-secondary" type="button" @click="close">
              {{ t('common.close') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, reactive, computed, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const DEFAULT_LEAD_DAYS = 14

// Format a Date as YYYY-MM-DD in local time (toISOString would shift to UTC
// and can roll the date back/forward a day depending on timezone).
const toDateString = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: {
      type: Boolean,
      default: false
    },
    backlogItem: {
      type: Object,
      default: null
    },
    mode: {
      type: String,
      default: 'create',
      validator: (value) => ['create', 'view'].includes(value)
    }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const form = reactive({
      supplier_name: '',
      quantity: 1,
      unit_cost: null,
      expected_delivery_date: '',
      notes: ''
    })
    const errors = reactive({})
    const submitting = ref(false)
    const submitError = ref(null)

    const purchaseOrder = ref(null)
    const loading = ref(false)
    const loadError = ref(null)
    // Incremented on every open so responses from a previous open are ignored
    let requestToken = 0

    const todayString = computed(() => toDateString(new Date()))

    const shortfall = computed(() => {
      if (!props.backlogItem) return 0
      return Math.max(0, props.backlogItem.quantity_needed - props.backlogItem.quantity_available)
    })

    const total = computed(() => {
      const qty = Number(form.quantity)
      const cost = Number(form.unit_cost)
      if (!Number.isFinite(qty) || !Number.isFinite(cost) || qty <= 0 || cost <= 0) return 0
      return qty * cost
    })

    // Amounts are stored in USD; formatters convert to JPY when the locale is ja
    const formatUnitCost = (amount) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, 2)
    const formatTotal = (amount) => formatCurrency(Number(amount) || 0, currentCurrency.value)
    const totalDisplay = computed(() => formatTotal(total.value))

    const statusClass = computed(() => {
      const status = (purchaseOrder.value?.status || '').toLowerCase()
      if (status === 'delivered' || status === 'received') return 'success'
      if (status === 'cancelled') return 'danger'
      if (status === 'shipped' || status === 'in_transit') return 'info'
      return 'warning'
    })

    const statusLabel = computed(() => {
      const status = purchaseOrder.value?.status
      if (!status) return ''
      const key = `purchaseOrder.statuses.${status.toLowerCase()}`
      const translated = t(key)
      // t() returns the key itself when no translation exists
      return translated === key ? status : translated
    })

    const clearErrors = () => {
      Object.keys(errors).forEach((key) => delete errors[key])
    }

    const resetForm = () => {
      const delivery = new Date()
      delivery.setDate(delivery.getDate() + DEFAULT_LEAD_DAYS)
      form.supplier_name = ''
      form.quantity = shortfall.value > 0 ? shortfall.value : 1
      form.unit_cost = null
      form.expected_delivery_date = toDateString(delivery)
      form.notes = ''
      clearErrors()
      submitting.value = false
      submitError.value = null
    }

    const validate = () => {
      clearErrors()
      if (!form.supplier_name.trim()) {
        errors.supplier_name = t('purchaseOrder.validation.supplierRequired')
      }
      const qty = Number(form.quantity)
      if (form.quantity === '' || form.quantity === null || !Number.isInteger(qty) || qty <= 0) {
        errors.quantity = t('purchaseOrder.validation.quantityPositive')
      }
      const cost = Number(form.unit_cost)
      if (form.unit_cost === '' || form.unit_cost === null || !Number.isFinite(cost) || cost <= 0) {
        errors.unit_cost = t('purchaseOrder.validation.unitCostPositive')
      }
      const dateStr = form.expected_delivery_date
      const parsed = /^\d{4}-\d{2}-\d{2}$/.test(dateStr) ? new Date(`${dateStr}T00:00:00`) : null
      if (!parsed || isNaN(parsed.getTime())) {
        errors.expected_delivery_date = t('purchaseOrder.validation.dateRequired')
      } else if (dateStr < todayString.value) {
        // YYYY-MM-DD strings compare correctly lexicographically
        errors.expected_delivery_date = t('purchaseOrder.validation.datePast')
      }
      return Object.keys(errors).length === 0
    }

    // FastAPI returns `detail` as a string for HTTPException and as an array for 422s
    const extractErrorMessage = (err, fallback) => {
      const detail = err?.response?.data?.detail
      if (typeof detail === 'string' && detail) return detail
      if (Array.isArray(detail) && detail.length) {
        return detail.map((d) => d.msg || String(d)).join('; ')
      }
      return fallback
    }

    const submit = async () => {
      if (submitting.value || !props.backlogItem) return
      if (!validate()) return

      submitting.value = true
      submitError.value = null
      const token = requestToken
      try {
        const created = await api.createPurchaseOrder({
          backlog_item_id: props.backlogItem.id,
          supplier_name: form.supplier_name.trim(),
          quantity: Number(form.quantity),
          unit_cost: Number(form.unit_cost),
          expected_delivery_date: form.expected_delivery_date,
          notes: form.notes.trim() || null
        })
        if (token !== requestToken) return
        emit('po-created', created)
      } catch (err) {
        console.error('Failed to create purchase order:', err)
        if (token !== requestToken) return
        submitError.value = extractErrorMessage(err, t('purchaseOrder.errors.createFailed'))
      } finally {
        if (token === requestToken) submitting.value = false
      }
    }

    const loadPurchaseOrder = async () => {
      if (!props.backlogItem) return
      const token = requestToken
      loading.value = true
      loadError.value = null
      purchaseOrder.value = null
      try {
        const po = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
        if (token !== requestToken) return
        purchaseOrder.value = po
      } catch (err) {
        console.error('Failed to load purchase order:', err)
        if (token !== requestToken) return
        loadError.value = err?.response?.status === 404
          ? t('purchaseOrder.errors.notFound')
          : extractErrorMessage(err, t('purchaseOrder.errors.loadFailed'))
      } finally {
        if (token === requestToken) loading.value = false
      }
    }

    // Reset state every time the modal opens
    watch(
      () => props.isOpen,
      (open) => {
        requestToken++
        if (!open) return
        resetForm()
        purchaseOrder.value = null
        loadError.value = null
        loading.value = false
        if (props.mode === 'view') loadPurchaseOrder()
      },
      { immediate: true }
    )

    const close = () => {
      emit('close')
    }

    const formatDate = (dateString) => {
      if (!dateString) return 'N/A'
      // Treat bare YYYY-MM-DD as a local date so it doesn't display as the previous day
      const date = /^\d{4}-\d{2}-\d{2}$/.test(dateString)
        ? new Date(`${dateString}T00:00:00`)
        : new Date(dateString)
      if (isNaN(date.getTime())) return dateString
      return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      })
    }

    return {
      t,
      translateProductName,
      form,
      errors,
      submitting,
      submitError,
      purchaseOrder,
      loading,
      loadError,
      todayString,
      shortfall,
      totalDisplay,
      statusClass,
      statusLabel,
      formatUnitCost,
      formatTotal,
      formatDate,
      submit,
      close
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 640px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.item-context {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 1rem;
  padding: 1rem 1.25rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  margin-bottom: 1.5rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1.5rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.shortfall {
  color: #dc2626;
  font-weight: 600;
}

.info-value.strong {
  font-weight: 700;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.form-field.full {
  grid-column: 1 / -1;
}

.field-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.field-input {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  color: #0f172a;
  background: white;
  font-family: inherit;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
  width: 100%;
  box-sizing: border-box;
}

textarea.field-input {
  resize: vertical;
}

.field-input:focus {
  outline: none;
  border-color: #64748b;
  box-shadow: 0 0 0 3px rgba(100, 116, 139, 0.15);
}

.field-input.invalid {
  border-color: #ef4444;
}

.field-input:disabled {
  background: #f8fafc;
  color: #64748b;
}

.field-error {
  font-size: 0.813rem;
  color: #dc2626;
}

.total-field {
  justify-content: flex-end;
}

.total-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
  padding: 0.25rem 0;
}

.alert-error {
  margin-top: 1.25rem;
  padding: 0.875rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  color: #991b1b;
  font-size: 0.875rem;
}

.state-message {
  padding: 2rem 0;
  text-align: center;
  color: #64748b;
  font-size: 0.938rem;
}

.po-details-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 1.25rem;
  border-bottom: 1px solid #e2e8f0;
  margin-bottom: 1.5rem;
}

.po-details-header .info-label {
  margin-bottom: 0.375rem;
}

.status-badge {
  padding: 0.375rem 0.875rem;
  border-radius: 6px;
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
  flex-shrink: 0;
}

.status-badge.warning {
  background: #fef3c7;
  color: #92400e;
}

.status-badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.status-badge.success {
  background: #d1fae5;
  color: #065f46;
}

.status-badge.danger {
  background: #fecaca;
  color: #991b1b;
}

.notes-block {
  margin-top: 1.5rem;
  padding-top: 1.25rem;
  border-top: 1px solid #e2e8f0;
}

.notes-text {
  margin: 0.5rem 0 0 0;
  font-size: 0.938rem;
  color: #334155;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary {
  padding: 0.625rem 1.25rem;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: #334155;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary:hover:not(:disabled) {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  padding: 0.625rem 1.25rem;
  background: #0f172a;
  border: 1px solid #0f172a;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: white;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
  border-color: #1e293b;
}

.btn-primary:disabled,
.btn-secondary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .modal-body {
    padding: 1.25rem;
  }
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
