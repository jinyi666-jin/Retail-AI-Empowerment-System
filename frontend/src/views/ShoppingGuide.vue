<template>
  <div class="shopping-guide">
    <div class="guide-layout">
      <!-- 对话区域 -->
      <div class="chat-section">
        <div class="card chat-container">
          <div class="card-header">
            <span>AI智能导购对话</span>
            <div class="header-actions">
              <!-- 购物车按钮 -->
              <button class="btn btn-outline btn-sm cart-btn" @click="showCart = !showCart">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                  <circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/>
                  <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>
                </svg>
                购物车
                <span v-if="cart.length" class="cart-badge">{{ cart.length }}</span>
              </button>
              <button class="btn btn-ghost btn-sm" @click="clearChat" :disabled="!sessionId">
                清空对话
              </button>
            </div>
          </div>

          <!-- 消息列表 -->
          <div class="chat-messages" ref="messagesRef">
            <div v-if="messages.length === 0" class="chat-welcome">
              <div class="welcome-icon">
                <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2">
                  <circle cx="11" cy="11" r="7" />
                  <path d="M21 21l-4.35-4.35M8 11h6M11 8v6" />
                </svg>
              </div>
              <p class="welcome-title">您好，我是您的专属AI导购</p>
              <p class="welcome-desc">告诉我您的需求，我将为您精准推荐合适的商品</p>
              <div class="welcome-suggestions">
                <button class="suggestion-chip" @click="quickAsk('我想买一款性价比高的蓝牙耳机')">🎧 蓝牙耳机推荐</button>
                <button class="suggestion-chip" @click="quickAsk('帮我推荐适合送女友的礼物')">🎁 送女友礼物</button>
                <button class="suggestion-chip" @click="quickAsk('有没有适合办公用的机械键盘？')">⌨️ 办公键盘</button>
                <button class="suggestion-chip" @click="quickAsk('推荐几款200元以内的双肩包')">🎒 双肩包推荐</button>
              </div>
            </div>

            <div v-for="(msg, i) in messages" :key="i" :class="['message-item', msg.role]">
              <div class="message-avatar">
                {{ msg.role === 'user' ? '我' : 'AI' }}
              </div>
              <div class="message-body">
                <div class="message-content" v-html="formatMessage(msg.content)"></div>
                <div v-if="msg.products && msg.products.length" class="product-cards">
                  <div v-for="p in msg.products" :key="p.id" class="product-mini-card">
                    <div class="product-mini-name">{{ p.name }}</div>
                    <div class="product-mini-info">
                      <span class="product-mini-price">¥{{ p.price }}</span>
                      <span v-if="p.original_price > p.price" class="product-mini-original">¥{{ p.original_price }}</span>
                    </div>
                    <div v-if="p.match_reason" class="product-mini-reason">{{ p.match_reason }}</div>
                    <div class="product-mini-actions">
                      <button class="btn btn-accent btn-sm btn-buy" @click.stop="buyNow(p)">立即购买</button>
                      <button class="btn btn-outline btn-sm btn-cart" @click.stop="addToCart(p)">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                          <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                        </svg>
                        加购
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 加载中 -->
            <div v-if="loading" class="message-item assistant">
              <div class="message-avatar">AI</div>
              <div class="message-body">
                <div class="typing-indicator">
                  <span></span><span></span><span></span>
                </div>
              </div>
            </div>
          </div>

          <!-- 输入区 -->
          <div class="chat-input-area">
            <input
              v-model="inputText"
              class="input chat-input"
              placeholder="输入您的需求，例如：推荐一款适合学生党的笔记本电脑..."
              @keydown.enter="sendMessage"
              :disabled="loading"
            />
            <button class="btn btn-accent" @click="sendMessage" :disabled="loading || !inputText.trim()">
              发送
            </button>
          </div>
        </div>
      </div>

      <!-- 右侧栏：偏好面板 + 购物车 -->
      <div class="preference-section">
        <!-- 偏好面板 -->
        <div class="card">
          <div class="card-header">用户偏好分析</div>
          <div v-if="Object.keys(preferences).length === 0" class="pref-empty">
            <p>对话中自动识别</p>
            <p style="font-size:12px;color:var(--text-muted);">开始对话后，系统将自动分析您的偏好</p>
          </div>
          <div v-else class="pref-list">
            <div v-if="preferences.categories?.length" class="pref-item">
              <span class="pref-label">偏好品类</span>
              <span class="pref-tags">
                <span v-for="c in preferences.categories" :key="c" class="tag tag-info">{{ c }}</span>
              </span>
            </div>
            <div v-if="preferences.styles?.length" class="pref-item">
              <span class="pref-label">风格偏好</span>
              <span class="pref-tags">
                <span v-for="s in preferences.styles" :key="s" class="tag tag-info">{{ s }}</span>
              </span>
            </div>
            <div v-if="preferences.price_min !== undefined" class="pref-item">
              <span class="pref-label">价格区间</span>
              <span class="pref-value">¥{{ preferences.price_min }} - ¥{{ preferences.price_max }}</span>
            </div>
            <div v-if="preferences.decision_factors?.length" class="pref-item">
              <span class="pref-label">决策因素</span>
              <span class="pref-tags">
                <span v-for="d in preferences.decision_factors" :key="d" class="tag tag-default">{{ d }}</span>
              </span>
            </div>
            <div v-if="preferences.quality_preference" class="pref-item">
              <span class="pref-label">品质偏好</span>
              <span class="pref-value">{{ qualityLabel(preferences.quality_preference) }}</span>
            </div>
          </div>
        </div>

        <!-- 购物车面板 -->
        <div class="card" style="margin-top:16px;">
          <div class="card-header">
            购物车
            <span v-if="cart.length" style="font-weight:400;font-size:12px;color:var(--text-muted);">{{ cart.length }} 件</span>
          </div>
          <div v-if="cart.length === 0" class="pref-empty">
            <p>购物车为空</p>
            <p style="font-size:12px;color:var(--text-muted);">点击商品"加购"按钮添加</p>
          </div>
          <div v-else class="cart-list">
            <div v-for="(item, idx) in cart" :key="idx" class="cart-item">
              <div class="cart-item-info">
                <div class="cart-item-name">{{ item.name }}</div>
                <div class="cart-item-price">¥{{ item.price }}</div>
              </div>
              <button class="btn btn-ghost btn-sm cart-remove" @click="removeFromCart(idx)" title="移除">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
              </button>
            </div>
            <div class="cart-total">
              <span>合计</span>
              <span class="cart-total-price">¥{{ cartTotal }}</span>
            </div>
            <button class="btn btn-accent btn-sm" style="width:100%;" @click="checkout">
              立即结算
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 结算弹窗 -->
    <div v-if="showCheckout" class="modal-overlay" @click.self="showCheckout = false">
      <div class="modal-content checkout-modal">
        <div class="modal-header">
          <h3>确认订单</h3>
          <button class="btn btn-ghost btn-sm" @click="showCheckout = false">✕</button>
        </div>
        <div class="modal-body">
          <div class="checkout-items">
            <div v-for="(item, idx) in checkoutItems" :key="idx" class="checkout-item">
              <span class="checkout-item-name">{{ item.name }}</span>
              <span class="checkout-item-price">¥{{ item.price }}</span>
            </div>
          </div>
          <div class="checkout-total">
            <span>应付总额</span>
            <span class="checkout-total-price">¥{{ checkoutTotal }}</span>
          </div>
          <div class="checkout-form">
            <div class="form-group">
              <label class="form-label">收货人</label>
              <input v-model="orderForm.name" class="input" placeholder="请输入收货人姓名" />
            </div>
            <div class="form-group">
              <label class="form-label">手机号</label>
              <input v-model="orderForm.phone" class="input" placeholder="请输入手机号" />
            </div>
            <div class="form-group">
              <label class="form-label">收货地址</label>
              <textarea v-model="orderForm.address" class="input" rows="2" placeholder="请输入收货地址"></textarea>
            </div>
          </div>
          <div class="checkout-actions">
            <button class="btn btn-outline" @click="showCheckout = false">返回修改</button>
            <button class="btn btn-accent" @click="submitOrder" :disabled="submitting">
              <span v-if="submitting" class="spinner" style="width:14px;height:14px;"></span>
              {{ submitting ? '提交中...' : '确认下单' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 下单成功弹窗 -->
    <div v-if="showSuccess" class="modal-overlay" @click.self="showSuccess = false">
      <div class="modal-content success-modal">
        <div class="success-icon">✓</div>
        <h3>下单成功！</h3>
        <p>订单编号：{{ orderNo }}</p>
        <p style="font-size:13px;color:var(--text-muted);">总金额 ¥{{ checkoutTotal }}</p>
        <button class="btn btn-accent" style="margin-top:16px;" @click="showSuccess = false; cart.length = 0">继续购物</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted } from 'vue'
import { chatAPI } from '../api'

const sessionId = ref('')
const inputText = ref('')
const messages = ref([])
const loading = ref(false)
const preferences = ref({})
const messagesRef = ref(null)

// ===== 购物车 =====
const cart = ref([])
const showCart = ref(false)
const showCheckout = ref(false)
const showSuccess = ref(false)
const submitting = ref(false)
const checkoutItems = ref([])
const checkoutTotal = ref(0)
const orderNo = ref('')

const orderForm = ref({
  name: localStorage.getItem('username') || '',
  phone: '',
  address: '',
})

const cartTotal = computed(() => {
  return cart.value.reduce((sum, item) => sum + item.price, 0).toFixed(2)
})

const addToCart = (product) => {
  const exists = cart.value.find(c => c.id === product.id)
  if (exists) {
    alert('该商品已在购物车中')
    return
  }
  cart.value.push({ ...product })
}

const removeFromCart = (idx) => {
  cart.value.splice(idx, 1)
}

const buyNow = (product) => {
  checkoutItems.value = [{ ...product }]
  checkoutTotal.value = product.price.toFixed(2)
  showCheckout.value = true
}

const checkout = () => {
  checkoutItems.value = [...cart.value]
  checkoutTotal.value = cartTotal.value
  showCheckout.value = true
}

const submitOrder = async () => {
  if (!orderForm.value.name.trim() || !orderForm.value.phone.trim() || !orderForm.value.address.trim()) {
    alert('请填写完整的收货信息')
    return
  }
  submitting.value = true
  // 模拟提交
  await new Promise(r => setTimeout(r, 800))
  orderNo.value = 'ORD' + Date.now().toString(36).toUpperCase()
  showCheckout.value = false
  showSuccess.value = true
  submitting.value = false
}

// ===== 对话功能 =====
onMounted(() => {
  const savedId = localStorage.getItem('guide_session_id')
  if (savedId) {
    sessionId.value = savedId
    loadHistory(savedId)
  }
})

const loadHistory = async (sid) => {
  try {
    const res = await chatAPI.getHistory(sid)
    if (res.success && res.history?.length) {
      let currentMsg = null
      res.history.forEach((h) => {
        if (h.role === 'user') {
          currentMsg = { role: 'user', content: h.content, products: [] }
          messages.value.push(currentMsg)
        } else {
          currentMsg = { role: 'assistant', content: h.content, products: [] }
          messages.value.push(currentMsg)
        }
      })
      scrollToBottom()
    }
  } catch (e) { /* ignore */ }
}

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text || loading.value) return

  messages.value.push({ role: 'user', content: text, products: [] })
  inputText.value = ''
  loading.value = true
  scrollToBottom()

  try {
    const res = await chatAPI.send(sessionId.value, text)
    if (res.success) {
      sessionId.value = res.session_id
      localStorage.setItem('guide_session_id', res.session_id)
      messages.value.push({
        role: 'assistant',
        content: res.response,
        products: res.products || [],
        branch: res.branch,
      })
      if (res.preferences && Object.keys(res.preferences).length) {
        preferences.value = res.preferences
      }
    } else {
      messages.value.push({
        role: 'assistant',
        content: res.response || '抱歉，暂时无法处理您的请求。',
        products: [],
      })
    }
  } catch (e) {
    messages.value.push({
      role: 'assistant',
      content: '网络连接异常，请稍后重试。您可以尝试输入 "推荐" 来获取商品建议。',
      products: [],
    })
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

const clearChat = async () => {
  messages.value.length = 0
  preferences.value = {}
  if (sessionId.value) {
    try { await chatAPI.clearHistory(sessionId.value) } catch (e) { /* ignore */ }
    sessionId.value = ''
    localStorage.removeItem('guide_session_id')
  }
}

const quickAsk = (text) => {
  inputText.value = text
  sendMessage()
}

const formatMessage = (text) => {
  if (!text) return ''
  return text.replace(/\n/g, '<br>')
}

const qualityLabel = (q) => {
  const labels = { budget: '平价刚需', standard: '标准品质', premium: '高端品质' }
  return labels[q] || q
}

const scrollToBottom = async () => {
  await nextTick()
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
  }
}
</script>

<style scoped>
.shopping-guide {
  height: 100%;
}

.guide-layout {
  display: flex;
  gap: 20px;
  height: calc(100vh - var(--header-height) - 40px);
}

/* ===== 对话区 ===== */
.chat-section {
  flex: 1;
  min-width: 0;
}

.chat-container {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.cart-btn {
  position: relative;
}

.cart-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  font-size: 11px;
  font-weight: 700;
  background: var(--color-danger);
  color: #fff;
  border-radius: 9px;
  margin-left: 2px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 欢迎状态 */
.chat-welcome {
  text-align: center;
  padding: 40px 20px;
  margin: auto;
}

.welcome-icon {
  color: var(--color-accent);
  margin-bottom: 16px;
}

.welcome-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.welcome-desc {
  font-size: 14px;
  color: var(--text-muted);
  margin-bottom: 24px;
}

.welcome-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}

.suggestion-chip {
  padding: 8px 14px;
  font-size: 13px;
  background: var(--color-accent-light);
  color: var(--color-accent);
  border: 1px solid transparent;
  border-radius: 20px;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
  font-family: inherit;
}

.suggestion-chip:hover {
  background: #dce6f0;
  border-color: var(--color-accent);
}

/* 消息 */
.message-item {
  display: flex;
  gap: 10px;
  padding: 0 16px;
}

.message-avatar {
  width: 32px;
  height: 32px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.message-item.user .message-avatar {
  background: var(--color-accent-light);
  color: var(--color-accent);
}

.message-item.assistant .message-avatar {
  background: var(--bg-page);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}

.message-body {
  flex: 1;
  min-width: 0;
}

.message-content {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
  word-break: break-word;
}

/* 商品卡片 */
.product-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}

.product-mini-card {
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 12px 14px;
  min-width: 200px;
  flex: 1;
  max-width: 280px;
  display: flex;
  flex-direction: column;
}

.product-mini-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.product-mini-info {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
}

.product-mini-price {
  font-size: 18px;
  font-weight: 700;
  color: var(--color-danger);
}

.product-mini-original {
  font-size: 12px;
  color: var(--text-muted);
  text-decoration: line-through;
}

.product-mini-reason {
  font-size: 12px;
  color: var(--color-success);
  margin-bottom: 10px;
}

.product-mini-actions {
  display: flex;
  gap: 6px;
  margin-top: auto;
}

.btn-buy {
  flex: 1;
  font-size: 12px;
  padding: 5px 10px;
}

.btn-cart {
  font-size: 12px;
  padding: 5px 10px;
}

/* 加载动画 */
.typing-indicator {
  display: flex;
  gap: 4px;
  padding: 8px 0;
}

.typing-indicator span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-muted);
  animation: typing 1.4s ease-in-out infinite;
}

.typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

@keyframes typing {
  0%, 60%, 100% { opacity: 0.3; transform: translateY(0); }
  30% { opacity: 1; transform: translateY(-4px); }
}

/* 输入区 */
.chat-input-area {
  display: flex;
  gap: 10px;
  padding: 12px 0 0;
  border-top: 1px solid var(--border-light);
}

.chat-input {
  flex: 1;
}

/* ===== 偏好面板 ===== */
.preference-section {
  width: 280px;
  flex-shrink: 0;
  overflow-y: auto;
}

.pref-empty {
  text-align: center;
  padding: 32px 16px;
  font-size: 13px;
  color: var(--text-muted);
}

.pref-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.pref-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pref-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.pref-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.pref-value {
  font-size: 13px;
  color: var(--text-primary);
}

/* ===== 购物车面板 ===== */
.cart-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.cart-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid var(--border-light);
}

.cart-item-info {
  min-width: 0;
  flex: 1;
}

.cart-item-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cart-item-price {
  font-size: 13px;
  color: var(--color-danger);
  font-weight: 600;
}

.cart-remove {
  flex-shrink: 0;
  color: var(--text-muted);
}

.cart-remove:hover {
  color: var(--color-danger);
}

.cart-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.cart-total-price {
  font-size: 18px;
  color: var(--color-danger);
}

/* ===== 结算弹窗 ===== */
.modal-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0, 0, 0, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: var(--bg-surface);
  border-radius: var(--radius-lg);
  width: 90%;
  max-width: 480px;
  max-height: 80vh;
  overflow-y: auto;
  box-shadow: var(--shadow-lg);
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color);
}

.modal-header h3 { font-size: 16px; font-weight: 600; }

.modal-body { padding: 20px; }

.checkout-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-light);
}

.checkout-item {
  display: flex;
  justify-content: space-between;
  font-size: 14px;
}

.checkout-item-name {
  color: var(--text-primary);
}

.checkout-item-price {
  color: var(--text-secondary);
  font-weight: 500;
}

.checkout-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-light);
}

.checkout-total-price {
  font-size: 22px;
  color: var(--color-danger);
}

.checkout-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.form-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
}

.checkout-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}

/* ===== 成功弹窗 ===== */
.success-modal {
  text-align: center;
  padding: 32px;
}

.success-icon {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: var(--color-success-bg);
  color: var(--color-success);
  font-size: 28px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 16px;
}

.success-modal h3 {
  font-size: 18px;
  margin-bottom: 8px;
}

.success-modal p {
  font-size: 14px;
  color: var(--text-primary);
  margin: 4px 0;
}
</style>
