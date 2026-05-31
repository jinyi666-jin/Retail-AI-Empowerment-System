<template>
  <div class="ticket-management">
    <!-- 统计条 -->
    <div class="stats-bar">
      <div class="stat-item">
        <span class="stat-num">{{ stats.total }}</span>
        <span class="stat-txt">全部工单</span>
      </div>
      <div class="stat-item warning">
        <span class="stat-num">{{ stats.human_review }}</span>
        <span class="stat-txt">待人工处理</span>
      </div>
      <div class="stat-item danger">
        <span class="stat-num">{{ stats.high_risk }}</span>
        <span class="stat-txt">高风险工单</span>
      </div>
      <div class="stat-item success">
        <span class="stat-num">{{ stats.ai_closed }}</span>
        <span class="stat-txt">AI已闭环</span>
      </div>
    </div>

    <!-- 筛选 + 操作 -->
    <div class="toolbar">
      <div class="filters">
        <select v-model="filterStatus" class="select" @change="loadTickets">
          <option value="">全部状态</option>
          <option value="pending">待处理</option>
          <option value="processing">处理中</option>
          <option value="ai_closed">AI已闭环</option>
          <option value="human_review">待人工审核</option>
          <option value="resolved">已解决</option>
          <option value="closed">已关闭</option>
        </select>
        <select v-model="filterCategory" class="select" @change="loadTickets">
          <option value="">全部分类</option>
          <option value="consulting">商品咨询</option>
          <option value="refund">退换货申请</option>
          <option value="complaint">投诉维权</option>
        </select>
        <select v-model="filterRisk" class="select" @change="loadTickets">
          <option value="">全部风险</option>
          <option value="low">低风险</option>
          <option value="medium">中风险</option>
          <option value="high">高风险</option>
        </select>
      </div>
      <button class="btn btn-outline btn-sm" @click="loadTickets">刷新</button>
    </div>

    <!-- 工单表格 -->
    <div class="card" style="margin-top:16px;">
      <div class="table-wrapper">
        <table v-if="tickets.length">
          <thead>
            <tr>
              <th>工单编号</th>
              <th>用户</th>
              <th>分类</th>
              <th>风险</th>
              <th>状态</th>
              <th>AI处理</th>
              <th>创建时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in tickets" :key="t.id">
              <td class="ticket-no">{{ t.ticket_no }}</td>
              <td>{{ t.user_name || '用户' + t.id }}</td>
              <td>
                <span class="tag tag-default">{{ categoryLabel(t.main_category) }}</span>
                <span v-if="t.sub_category" style="margin-left:4px;font-size:12px;color:var(--text-muted);">
                  / {{ t.sub_category }}
                </span>
              </td>
              <td>
                <span :class="['tag', riskTagClass(t.risk_level)]">{{ riskLabel(t.risk_level) }}</span>
              </td>
              <td>
                <span :class="['tag', statusTagClass(t.status)]">{{ statusLabel(t.status) }}</span>
              </td>
              <td class="cell-clamp">{{ t.ai_reply || '-' }}</td>
              <td style="font-size:12px;color:var(--text-muted);white-space:nowrap;">
                {{ formatTime(t.created_at) }}
              </td>
              <td>
                <button class="btn btn-ghost btn-sm" @click="openDetail(t.id)">查看</button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty-state">
          <p>暂无工单数据</p>
        </div>
      </div>

      <!-- 分页 -->
      <div v-if="total > pageSize" class="pagination">
        <button :disabled="page === 1" @click="page--; loadTickets()">上一页</button>
        <span style="padding:0 12px;font-size:13px;color:var(--text-secondary);">
          第 {{ page }} / {{ Math.ceil(total / pageSize) }} 页
        </span>
        <button :disabled="page >= Math.ceil(total / pageSize)" @click="page++; loadTickets()">下一页</button>
      </div>
    </div>

    <!-- 工单详情弹窗 -->
    <div v-if="showDetail" class="modal-overlay" @click.self="showDetail = false">
      <div class="modal-content">
        <div class="modal-header">
          <h3>工单详情 - {{ detail?.ticket_no }}</h3>
          <button class="btn btn-ghost btn-sm" @click="showDetail = false">✕</button>
        </div>
        <div v-if="detail" class="modal-body">
          <div class="detail-grid">
            <div class="detail-item">
              <span class="detail-label">用户诉求</span>
              <p class="detail-value">{{ detail.user_request }}</p>
            </div>
            <div class="detail-item">
              <span class="detail-label">分类</span>
              <p class="detail-value">
                {{ categoryLabel(detail.main_category) }} / {{ detail.sub_category }}
              </p>
            </div>
            <div class="detail-item">
              <span class="detail-label">AI诊断</span>
              <p class="detail-value">{{ detail.ai_diagnosis || '无' }}</p>
            </div>
            <div class="detail-item">
              <span class="detail-label">AI回复</span>
              <p class="detail-value">{{ detail.ai_reply || '无' }}</p>
            </div>
            <div class="detail-item">
              <span class="detail-label">人工处理</span>
              <p class="detail-value">{{ detail.human_reply || '暂无人工处理' }}</p>
            </div>
            <div class="detail-item">
              <span class="detail-label">状态</span>
              <p class="detail-value">
                <span :class="['tag', statusTagClass(detail.status)]">{{ statusLabel(detail.status) }}</span>
                <span v-if="detail.is_high_risk" class="tag tag-danger" style="margin-left:8px;">高风险</span>
              </p>
            </div>
          </div>

          <!-- 人工处理操作 -->
          <div v-if="detail.need_human && detail.status === 'human_review'" class="review-section">
            <h4 style="margin-bottom:12px;">人工处理</h4>
            <textarea v-model="reviewReply" class="input" rows="4" placeholder="输入处理意见..."></textarea>
            <div class="review-actions">
              <button class="btn btn-accent btn-sm" @click="submitReview('resolve')" :disabled="!reviewReply.trim()">
                确认解决
              </button>
              <button class="btn btn-outline btn-sm" @click="submitReview('close')">关闭工单</button>
            </div>
          </div>

          <!-- 操作日志 -->
          <div class="log-section" style="margin-top:20px;">
            <h4 style="margin-bottom:8px;">操作日志</h4>
            <div v-if="logs.length" class="log-list">
              <div v-for="log in logs" :key="log.id" class="log-item">
                <span class="tag" :class="log.operator_type === 'ai' ? 'tag-info' : 'tag-default'">
                  {{ log.operator_type === 'ai' ? 'AI' : '人工' }}
                </span>
                <span class="log-action">{{ log.action }}</span>
                <span class="log-time">{{ formatTime(log.created_at) }}</span>
              </div>
            </div>
            <p v-else style="font-size:13px;color:var(--text-muted);">暂无操作记录</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ticketAPI } from '../api'

const tickets = ref([])
const stats = ref({ total: 0, pending: 0, human_review: 0, high_risk: 0, ai_closed: 0 })
const page = ref(1)
const pageSize = 20
const total = ref(0)
const filterStatus = ref('')
const filterCategory = ref('')
const filterRisk = ref('')

const showDetail = ref(false)
const detail = ref(null)
const logs = ref([])
const reviewReply = ref('')

onMounted(() => {
  loadStats()
  loadTickets()
})

const loadStats = async () => {
  try {
    const res = await ticketAPI.getStats()
    if (res.success) {
      stats.value = {
        total: res.total || 0,
        human_review: res.by_status?.human_review || 0,
        high_risk: res.high_risk || 0,
        ai_closed: res.by_status?.ai_closed || 0,
      }
    }
  } catch (e) { /* ignore */ }
}

const loadTickets = async () => {
  try {
    const params = { page: page.value, page_size: pageSize }
    if (filterStatus.value) params.status = filterStatus.value
    if (filterCategory.value) params.main_category = filterCategory.value
    if (filterRisk.value) params.risk_level = filterRisk.value

    const res = await ticketAPI.getList(params)
    if (res.success) {
      tickets.value = res.tickets || []
      total.value = res.total || 0
    }
  } catch (e) { /* ignore */ }
}

const openDetail = async (id) => {
  try {
    const res = await ticketAPI.getDetail(id)
    if (res.success) {
      detail.value = res.ticket
      logs.value = res.logs || []
      showDetail.value = true
    }
  } catch (e) { /* ignore */ }
}

const submitReview = async (action) => {
  if (!detail.value) return
  try {
    const res = await ticketAPI.review({
      ticket_id: detail.value.id,
      operator_name: localStorage.getItem('username') || 'admin',
      action: action,
      human_reply: reviewReply.value,
      final_status: action === 'resolve' ? 'resolved' : 'closed',
    })
    if (res.success) {
      showDetail.value = false
      loadTickets()
      loadStats()
    }
  } catch (e) { /* ignore */ }
}

// 标签转换
const categoryLabel = (c) => ({ consulting: '商品咨询', refund: '退换货', complaint: '投诉维权' }[c] || c)
const riskLabel = (r) => ({ low: '低风险', medium: '中风险', high: '高风险' }[r] || r)
const statusLabel = (s) => ({
  pending: '待处理', processing: '处理中', ai_closed: 'AI已闭环',
  human_review: '待审核', resolved: '已解决', closed: '已关闭',
}[s] || s)
const riskTagClass = (r) => ({ low: 'tag-success', medium: 'tag-warning', high: 'tag-danger' }[r] || 'tag-default')
const statusTagClass = (s) => ({
  pending: 'tag-default', processing: 'tag-info', ai_closed: 'tag-success',
  human_review: 'tag-warning', resolved: 'tag-success', closed: 'tag-default',
}[s] || 'tag-default')

const formatTime = (t) => {
  if (!t) return ''
  const d = new Date(t)
  return d.toLocaleDateString('zh-CN') + ' ' + d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>

<style scoped>
.ticket-management {
  max-width: 1300px;
}

.stats-bar {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}

.stat-item {
  flex: 1;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 14px 18px;
  display: flex;
  flex-direction: column;
}

.stat-num {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary);
}

.stat-txt {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.stat-item.warning .stat-num { color: var(--color-warning); }
.stat-item.danger .stat-num { color: var(--color-danger); }
.stat-item.success .stat-num { color: var(--color-success); }

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.filters {
  display: flex;
  gap: 8px;
}

.ticket-no {
  font-family: 'SF Mono', 'Consolas', monospace;
  font-size: 12px;
  color: var(--color-accent);
}

.cell-clamp {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--text-secondary);
}

.empty-state {
  text-align: center;
  padding: 48px;
  color: var(--text-muted);
}

/* ===== 详情弹窗 ===== */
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
  max-width: 700px;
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

.modal-header h3 {
  font-size: 16px;
  font-weight: 600;
}

.modal-body {
  padding: 20px;
}

.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.detail-item {
  min-width: 0;
}

.detail-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
}

.detail-value {
  font-size: 14px;
  color: var(--text-primary);
  margin-top: 4px;
  word-break: break-word;
  line-height: 1.6;
}

.review-section {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border-light);
}

.review-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.log-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.log-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.log-action {
  color: var(--text-secondary);
  flex: 1;
}

.log-time {
  color: var(--text-muted);
  font-size: 11px;
}
</style>
