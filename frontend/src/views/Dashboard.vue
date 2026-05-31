<template>
  <div class="dashboard">
    <!-- 统计卡片 -->
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-value">{{ stats.ticketsTotal }}</div>
        <div class="stat-label">工单总数</div>
        <div class="stat-sub">待处理 {{ stats.ticketsPending }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.contentsTotal }}</div>
        <div class="stat-label">已生成内容</div>
        <div class="stat-sub">已发布 {{ stats.contentsPublished }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.productsTotal }}</div>
        <div class="stat-label">商品数量</div>
        <div class="stat-sub">在线商品 {{ stats.productsActive }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-value status-ok">运行中</div>
        <div class="stat-label">系统状态</div>
        <div class="stat-sub">服务正常</div>
      </div>
    </div>

    <!-- 系统信息 -->
    <div class="card" style="margin-top: 20px;">
      <div class="card-header">系统总览</div>
      <div class="info-grid">
        <div class="info-item">
          <span class="info-label">AI模型</span>
          <span class="info-value">DeepSeek Chat</span>
        </div>
        <div class="info-item">
          <span class="info-label">流程引擎</span>
          <span class="info-value">LangGraph</span>
        </div>
        <div class="info-item">
          <span class="info-label">缓存服务</span>
          <span class="info-value">Redis</span>
        </div>
        <div class="info-item">
          <span class="info-label">数据库</span>
          <span class="info-value">MySQL 8.0</span>
        </div>
        <div class="info-item">
          <span class="info-label">前端框架</span>
          <span class="info-value">Vue 3</span>
        </div>
        <div class="info-item">
          <span class="info-label">后端框架</span>
          <span class="info-value">FastAPI</span>
        </div>
      </div>
    </div>

    <!-- 快捷入口 -->
    <div class="quick-actions" style="margin-top: 20px;">
      <router-link to="/guide" class="action-card">
        <div class="action-icon">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="11" cy="11" r="7" /><path d="M21 21l-4.35-4.35" />
          </svg>
        </div>
        <div class="action-text">
          <div class="action-title">AI智能导购</div>
          <div class="action-desc">开启多轮互动商品推荐</div>
        </div>
      </router-link>

      <router-link to="/tickets" class="action-card">
        <div class="action-icon">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <polyline points="14 2 14 8 20 8" />
          </svg>
        </div>
        <div class="action-text">
          <div class="action-title">售后工单管理</div>
          <div class="action-desc">查看和处理售后工单</div>
        </div>
      </router-link>

      <router-link to="/content" class="action-card">
        <div class="action-icon">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <polygon points="12 2 22 8.5 22 15.5 12 22 2 15.5 2 8.5 12 2" />
          </svg>
        </div>
        <div class="action-text">
          <div class="action-title">商品内容生产</div>
          <div class="action-desc">AI自动生成商品文案</div>
        </div>
      </router-link>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ticketAPI, contentAPI, chatAPI } from '../api'

const stats = ref({
  ticketsTotal: 0,
  ticketsPending: 0,
  contentsTotal: 0,
  contentsPublished: 0,
  productsTotal: 0,
  productsActive: 0,
})

onMounted(async () => {
  try {
    const [ticketStats] = await Promise.allSettled([
      ticketAPI.getStats(),
    ])

    if (ticketStats.status === 'fulfilled' && ticketStats.value.success) {
      stats.value.ticketsTotal = ticketStats.value.total || 0
      stats.value.ticketsPending = ticketStats.value.by_status?.pending || 0
    }

    // 获取商品数量
    try {
      const productRes = await chatAPI.searchProducts('', '', 1)
      if (productRes.success) {
        stats.value.productsTotal = productRes.total || 0
        stats.value.productsActive = productRes.total || 0
      }
    } catch (e) { /* ignore */ }

    // 获取内容统计
    try {
      const contentRes = await contentAPI.getList({})
      if (contentRes.success) {
        stats.value.contentsTotal = contentRes.total || 0
        stats.value.contentsPublished = contentRes.contents?.filter(c => c.status === 'published').length || 0
      }
    } catch (e) { /* ignore */ }
  } catch (e) { /* ignore */ }
})
</script>

<style scoped>
.dashboard {
  max-width: 1100px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.stat-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  padding: 20px 24px;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.stat-value.status-ok {
  font-size: 20px;
  color: var(--color-success);
}

.stat-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.stat-sub {
  font-size: 12px;
  color: var(--text-muted);
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.info-item {
  display: flex;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px solid var(--border-light);
}

.info-label {
  font-size: 13px;
  color: var(--text-secondary);
}

.info-value {
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 500;
}

.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.action-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  text-decoration: none;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.action-card:hover {
  border-color: var(--color-accent);
  box-shadow: var(--shadow-md);
}

.action-icon {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-accent-light);
  color: var(--color-accent);
  border-radius: var(--radius-md);
  flex-shrink: 0;
}

.action-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 2px;
}

.action-desc {
  font-size: 12px;
  color: var(--text-muted);
}

@media (max-width: 768px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .quick-actions {
    grid-template-columns: 1fr;
  }
  .info-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
