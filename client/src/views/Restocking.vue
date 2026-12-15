<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error && !hasData" class="error">{{ error }}</div>
    <div v-else>
      <!-- Refresh failure after a successful load: keep the controls visible -->
      <div v-if="error" class="error">{{ error }}</div>

      <!-- Budget control -->
      <div class="card budget-card">
        <div class="budget-layout">
          <div class="budget-value">
            <div class="budget-label">{{ t('restocking.budget') }}</div>
            <div class="budget-amount">{{ money(budget) }}</div>
          </div>
          <div class="budget-slider">
            <input
              type="range"
              min="0"
              :max="sliderMax"
              step="500"
              v-model.number="budget"
              :aria-label="t('restocking.budgetSlider')"
            />
            <div class="slider-scale">
              <span>{{ money(0) }}</span>
              <span>{{ money(sliderMax) }}</span>
            </div>
          </div>
          <div class="budget-full">
            <div class="budget-label">{{ t('restocking.fullRestockCost') }}</div>
            <div class="budget-full-amount">{{ money(fullRestockCost) }}</div>
            <div class="budget-hint">{{ t('restocking.fullRestockHint') }}</div>
          </div>
        </div>
        <p class="how-it-works">{{ t('restocking.howItWorks') }}</p>
      </div>

      <!-- Summary tiles -->
      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.summary.budget') }}</div>
          <div class="stat-value">{{ money(recommendedBudget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.summary.recommendedSpend') }}</div>
          <div class="stat-value">{{ money(totalCost) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.summary.remaining') }}</div>
          <div class="stat-value">{{ money(remainingBudget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.summary.itemsRecommended') }}</div>
          <div class="stat-value">{{ items.length }}</div>
        </div>
      </div>

      <!-- Order confirmation / failure -->
      <div v-if="orderSuccess" class="notice notice-success" role="status">
        <span>
          {{ t('restocking.orderPlaced', {
            orderNumber: orderSuccess.order_number,
            date: formatDate(orderSuccess.expected_delivery)
          }) }}
        </span>
        <router-link to="/orders" class="notice-link">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="orderError" class="notice notice-error" role="alert">{{ orderError }}</div>

      <!-- Recommendations -->
      <div :class="['card', { refreshing: pending }]">
        <div class="card-header card-header-row">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ items.length }})</h3>
          <button
            class="place-order-btn"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
        <div v-if="items.length === 0" class="empty-state">{{ t('restocking.noRecommendations') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.name') }}</th>
                <th>{{ t('restocking.table.warehouse') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.onHand') }}</th>
                <th class="num">{{ t('restocking.table.shortfall') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <!-- SKU is unique per recommendation list (one row per inventory item) -->
              <tr v-for="item in items" :key="item.sku">
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td>{{ translateWarehouse(item.warehouse) }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td class="num">{{ item.quantity_on_hand.toLocaleString() }}</td>
                <td class="num">{{ item.shortfall.toLocaleString() }}</td>
                <td class="num">
                  <strong>{{ item.recommended_quantity.toLocaleString() }}</strong>
                  <!-- Fewer units than the shortfall means the budget ran out mid-item -->
                  <span v-if="item.recommended_quantity < item.shortfall" class="badge warning partial-badge">
                    {{ t('restocking.partial') }}
                  </span>
                </td>
                <td class="num">{{ unitMoney(item.unit_cost) }}</td>
                <td class="num"><strong>{{ money(item.line_total) }}</strong></td>
                <td class="num">{{ t('restocking.days', { count: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Unfunded items -->
      <div v-if="unfunded.length > 0" :class="['card', { refreshing: pending }]">
        <div class="card-header">
          <div>
            <h3 class="card-title">{{ t('restocking.unfunded') }} ({{ unfunded.length }})</h3>
            <p class="card-subtitle">{{ t('restocking.unfundedDescription') }}</p>
          </div>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.name') }}</th>
                <th>{{ t('restocking.table.warehouse') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.shortfall') }}</th>
                <th class="num">{{ t('restocking.table.costToFund') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in unfunded" :key="item.sku">
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td>{{ translateWarehouse(item.warehouse) }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td class="num">{{ item.shortfall.toLocaleString() }}</td>
                <td class="num">{{ money(item.shortfall * item.unit_cost) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

// Wait this long after the last slider movement before requesting
const DEBOUNCE_MS = 300

export default {
  name: 'Restocking',
  setup() {
    const { t, currentLocale, currentCurrency, translateProductName, translateWarehouse } = useI18n()
    // Period and status filters don't apply to restocking
    const { selectedLocation, selectedCategory, getCurrentFilters } = useFilters()

    // Raw state
    const loading = ref(true)        // first load only; later refreshes keep the table visible
    const error = ref(null)
    const budget = ref(0)            // always USD
    const recommendations = ref(null)
    const pending = ref(false)       // a request is queued or in flight
    const submitting = ref(false)
    const orderSuccess = ref(null)
    const orderError = ref(null)

    let debounceTimer = null
    // Incremented per request so responses arriving out of order can be ignored
    let requestId = 0
    let initialised = false

    // Derived state
    const hasData = computed(() => recommendations.value !== null)
    const items = computed(() => recommendations.value?.items ?? [])
    const unfunded = computed(() => recommendations.value?.unfunded ?? [])
    const totalCost = computed(() => recommendations.value?.total_cost ?? 0)
    const remainingBudget = computed(() => recommendations.value?.remaining_budget ?? 0)
    const recommendedBudget = computed(() => recommendations.value?.budget ?? budget.value)
    const fullRestockCost = computed(() => recommendations.value?.full_restock_cost ?? 0)

    // Slider max is the full restock cost rounded up to the next 1,000
    const sliderMax = computed(() => Math.max(1000, Math.ceil(fullRestockCost.value / 1000) * 1000))

    // Only order what is on screen: not while a newer request is pending, or
    // when the displayed budget no longer matches the slider
    const canPlaceOrder = computed(() => {
      return items.value.length > 0 && !submitting.value && !pending.value
    })

    const money = (amount) => formatCurrency(amount, currentCurrency.value)
    // Unit costs need cents (e.g. $89.50); whole-dollar rounding would misstate them
    const unitMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return ''
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    const loadRecommendations = async () => {
      const myId = ++requestId
      pending.value = true
      try {
        const filters = getCurrentFilters()
        const data = await api.getRestockRecommendations(budget.value, {
          warehouse: filters.warehouse,
          category: filters.category
        })
        // A newer request has been issued; drop this response
        if (myId !== requestId) return

        recommendations.value = data
        error.value = null

        const max = Math.max(1000, Math.ceil(data.full_restock_cost / 1000) * 1000)
        if (!initialised) {
          // First load: default to roughly half of the max, snapped to the slider step
          initialised = true
          budget.value = Math.round(max / 2 / 500) * 500
          return loadRecommendations()
        }
        // Filters may have shrunk the max below the current budget; clamp (triggers refetch via watch)
        if (budget.value > max) budget.value = max
      } catch (err) {
        if (myId !== requestId) return
        error.value = t('restocking.loadFailed') + ': ' + err.message
        console.error('Restock load error:', err)
      } finally {
        if (myId === requestId) {
          pending.value = false
          loading.value = false
        }
      }
    }

    // Debounced fetch while the slider is dragged
    watch(budget, () => {
      if (!initialised) return
      pending.value = true
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, DEBOUNCE_MS)
    })

    // Location/category changes refetch right away
    watch([selectedLocation, selectedCategory], () => {
      clearTimeout(debounceTimer)
      loadRecommendations()
    })

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return
      submitting.value = true
      orderSuccess.value = null
      orderError.value = null
      try {
        // Use the budget the recommendations were computed for, not the slider
        const order = await api.createRestockOrder({
          budget: recommendations.value.budget,
          items: items.value.map(item => ({ sku: item.sku, quantity: item.recommended_quantity }))
        })
        orderSuccess.value = order
        await loadRecommendations()
      } catch (err) {
        // Surface the API's detail message (400s), falling back to a generic one
        const detail = err.response?.data?.detail
        orderError.value = typeof detail === 'string' ? detail : t('restocking.orderFailed')
        console.error('Place order error:', err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadRecommendations)
    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      loading,
      error,
      hasData,
      budget,
      sliderMax,
      fullRestockCost,
      recommendedBudget,
      totalCost,
      remainingBudget,
      items,
      unfunded,
      pending,
      submitting,
      canPlaceOrder,
      orderSuccess,
      orderError,
      money,
      unitMoney,
      formatDate,
      placeOrder,
      translateProductName,
      translateWarehouse
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

/* Value | slider | full-cost reference */
.budget-layout {
  display: grid;
  grid-template-columns: 220px 1fr 240px;
  gap: 2rem;
  align-items: center;
}

.budget-label {
  font-size: 0.813rem;
  font-weight: 500;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}

.budget-amount {
  font-size: 2rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-full-amount {
  font-size: 1.25rem;
  font-weight: 600;
  color: #0f172a;
}

.budget-hint {
  font-size: 0.813rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.budget-slider input[type='range'] {
  width: 100%;
  accent-color: #3b82f6;
  cursor: pointer;
}

.slider-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.how-it-works {
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid #e2e8f0;
  font-size: 0.813rem;
  color: #64748b;
  line-height: 1.5;
}

.card-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}

.card-subtitle {
  font-size: 0.813rem;
  color: #64748b;
  margin-top: 0.25rem;
}

/* Dim stale data while a new request is queued or in flight */
.refreshing {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.num {
  text-align: right;
}

.partial-badge {
  margin-left: 0.5rem;
}

.empty-state {
  padding: 2rem 1.5rem;
  text-align: center;
  color: #64748b;
}

.place-order-btn {
  background: #3b82f6;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.place-order-btn:hover:not(:disabled) {
  background: #2563eb;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.notice {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  padding: 0.875rem 1.25rem;
  border-radius: 8px;
  margin-bottom: 1.5rem;
  font-size: 0.875rem;
}

.notice-success {
  background: #dcfce7;
  color: #166534;
  border: 1px solid #bbf7d0;
}

.notice-error {
  background: #fee2e2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.notice-link {
  color: #166534;
  font-weight: 600;
  text-decoration: underline;
}

@media (max-width: 900px) {
  .budget-layout {
    grid-template-columns: 1fr;
    gap: 1rem;
  }
}
</style>
