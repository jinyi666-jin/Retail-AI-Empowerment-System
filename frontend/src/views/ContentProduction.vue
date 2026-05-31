<template>
  <div class="content-production">
    <!-- 操作栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <h3 style="font-size:15px;font-weight:600;">商品内容生产</h3>
      </div>
      <div class="toolbar-right">
        <button class="btn btn-accent" @click="showGenerate = true">新建生成</button>
      </div>
    </div>

    <!-- 生成表单面板 -->
    <div v-if="showGenerate" class="card" style="margin-top:16px;">
      <div class="card-header">
        {{ editingProduct ? '编辑：' + editingProduct.name : '新建AI内容生成' }}
        <button class="btn btn-ghost btn-sm" @click="showGenerate = false; editingProduct = null;">关闭</button>
      </div>
      <div class="generate-form">
        <div class="form-row">
          <div class="form-col">
            <label class="form-label">商品名称</label>
            <input v-model="genForm.product_name" class="input" placeholder="输入商品名称" />
          </div>
          <div class="form-col">
            <label class="form-label">品类</label>
            <input v-model="genForm.category" class="input" placeholder="如：蓝牙耳机" />
          </div>
        </div>
        <div class="form-row">
          <div class="form-col">
            <label class="form-label">品牌</label>
            <input v-model="genForm.brand" class="input" placeholder="品牌名称" />
          </div>
          <div class="form-col">
            <label class="form-label">价格 (¥)</label>
            <input v-model.number="genForm.price" type="number" class="input" placeholder="99.00" />
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">商品卖点（每行一个）</label>
          <textarea v-model="genForm.featuresText" class="input" rows="3" placeholder="输入核心卖点，每行一个..."></textarea>
        </div>
        <div class="form-group">
          <label class="form-label">规格参数（JSON格式）</label>
          <textarea v-model="genForm.specsText" class="input" rows="3" placeholder='{"颜色": "黑色", "重量": "50g"}'></textarea>
        </div>
        <button class="btn btn-accent" @click="startGenerate" :disabled="generating">
          <span v-if="generating" class="spinner" style="width:14px;height:14px;"></span>
          {{ generating ? 'AI生成中...' : '开始AI生成' }}
        </button>
      </div>
    </div>

    <!-- 内容列表 -->
    <div class="card" style="margin-top:16px;">
      <div class="card-header">
        生成内容列表
        <span style="font-size:12px;color:var(--text-muted);font-weight:400;">共 {{ total }} 条</span>
      </div>

      <div class="table-wrapper">
        <table v-if="contents.length">
          <thead>
            <tr>
              <th>商品</th>
              <th>AI生成标题</th>
              <th>合规状态</th>
              <th>迭代</th>
              <th>状态</th>
              <th>生成时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in contents" :key="c.id">
              <td>{{ c.product_name }}</td>
              <td class="cell-clamp">{{ c.title || '生成中...' }}</td>
              <td>
                <span :class="['tag', c.compliance_status === 'passed' ? 'tag-success' : c.compliance_status === 'rejected' ? 'tag-danger' : 'tag-default']">
                  {{ c.compliance_status === 'passed' ? '合规通过' : c.compliance_status === 'rejected' ? '合规未通过' : '待校验' }}
                </span>
              </td>
              <td>{{ c.compliance_iterations }} 次</td>
              <td><span :class="['tag', statusTagClass(c.status)]">{{ statusLabel(c.status) }}</span></td>
              <td style="font-size:12px;color:var(--text-muted);">{{ formatTime(c.created_at) }}</td>
              <td>
                <button class="btn btn-ghost btn-sm" @click="viewContent(c.id)">查看</button>
                <button class="btn btn-ghost btn-sm" style="color:var(--color-danger);" @click="deleteContent(c.id)">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty-state">
          <p>暂无生成内容，点击"新建生成"开始</p>
        </div>
      </div>

      <div v-if="total > pageSize" class="pagination">
        <button :disabled="page === 1" @click="page--; loadContents()">上一页</button>
        <span style="padding:0 12px;font-size:13px;color:var(--text-secondary);">
          第 {{ page }} / {{ Math.ceil(total / pageSize) }} 页
        </span>
        <button :disabled="page >= Math.ceil(total / pageSize)" @click="page++; loadContents()">下一页</button>
      </div>
    </div>

    <!-- 内容详情弹窗 -->
    <div v-if="showDetail" class="modal-overlay" @click.self="showDetail = false">
      <div class="modal-content content-detail-modal">
        <div class="modal-header">
          <h3>{{ contentDetail?.product_name }} - AI生成内容</h3>
          <button class="btn btn-ghost btn-sm" @click="showDetail = false">✕</button>
        </div>
        <div v-if="contentDetail" class="modal-body">
          <div class="content-section">
            <h4>AI生成标题</h4>
            <div class="content-display">
              <input v-if="editingField === 'title'" v-model="editValue" class="input" />
              <p v-else>{{ contentDetail.title || '无' }}</p>
              <button class="btn btn-ghost btn-sm" @click="startEdit('title', contentDetail.title)">编辑</button>
            </div>
          </div>
          <div class="content-section">
            <h4>AI生成详情页文案</h4>
            <div class="content-display">
              <textarea v-if="editingField === 'detail_html'" v-model="editValue" class="input" rows="8"></textarea>
              <div v-else class="html-preview" v-html="contentDetail.detail_html || '<p>暂无详情内容</p>'"></div>
              <button class="btn btn-ghost btn-sm" @click="startEdit('detail_html', contentDetail.detail_html)">编辑</button>
            </div>
          </div>
          <div class="content-section" v-if="contentDetail.keywords?.length">
            <h4>关键词</h4>
            <div class="tag-list">
              <span v-for="k in contentDetail.keywords" :key="k" class="tag tag-info">{{ k }}</span>
            </div>
          </div>
          <div class="content-section" v-if="contentDetail.selling_points?.length">
            <h4>核心卖点</h4>
            <ul class="selling-list">
              <li v-for="s in contentDetail.selling_points" :key="s">{{ s }}</li>
            </ul>
          </div>
          <div v-if="editingField" class="edit-actions">
            <button class="btn btn-accent btn-sm" @click="saveEdit">保存修改</button>
            <button class="btn btn-outline btn-sm" @click="cancelEdit">取消</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { contentAPI } from '../api'

const contents = ref([])
const page = ref(1)
const pageSize = 20
const total = ref(0)
const showGenerate = ref(false)
const generating = ref(false)
const editingProduct = ref(null)

const genForm = ref({
  product_name: '',
  category: '',
  brand: '',
  price: 0,
  featuresText: '',
  specsText: '',
})

const showDetail = ref(false)
const contentDetail = ref(null)
const editingField = ref('')
const editValue = ref('')

onMounted(() => { loadContents() })

const loadContents = async () => {
  try {
    const res = await contentAPI.getList({ page: page.value, page_size: pageSize })
    if (res.success) {
      contents.value = res.contents || []
      total.value = res.total || 0
    }
  } catch (e) { /* ignore */ }
}

const startGenerate = async () => {
  const name = genForm.value.product_name.trim()
  if (!name) return

  generating.value = true
  const features = genForm.value.featuresText.split('\n').filter(Boolean)
  let specs = {}
  try { specs = JSON.parse(genForm.value.specsText || '{}') } catch (e) { specs = {} }

  try {
    const res = await contentAPI.generate({
      product_id: Date.now(),
      product_name: name,
      specs,
      features,
      extra_info: {
        category: genForm.value.category,
        brand: genForm.value.brand,
        price: genForm.value.price,
      },
    })
    if (res.success) {
      showGenerate.value = false
      genForm.value = { product_name: '', category: '', brand: '', price: 0, featuresText: '', specsText: '' }
      loadContents()
    }
  } catch (e) { /* ignore */ }
  generating.value = false
}

const viewContent = async (id) => {
  try {
    const res = await contentAPI.getDetail(id)
    if (res.success) {
      contentDetail.value = res.content
      showDetail.value = true
    }
  } catch (e) { /* ignore */ }
}

const deleteContent = async (id) => {
  if (!confirm('确定删除这条内容？')) return
  try {
    await contentAPI.delete(id)
    loadContents()
  } catch (e) { /* ignore */ }
}

const startEdit = (field, value) => {
  editingField.value = field
  editValue.value = value || ''
}

const cancelEdit = () => {
  editingField.value = ''
  editValue.value = ''
}

const saveEdit = async () => {
  if (!contentDetail.value) return
  try {
    await contentAPI.edit({
      content_id: contentDetail.value.id,
      editor_name: localStorage.getItem('username') || 'admin',
      field: editingField.value,
      new_value: editValue.value,
    })
    // 更新本地显示
    contentDetail.value[editingField.value] = editValue.value
    cancelEdit()
    loadContents()
  } catch (e) { /* ignore */ }
}

const statusLabel = (s) => ({ draft: '草稿', review: '待审核', published: '已发布', rejected: '已驳回' }[s] || s)
const statusTagClass = (s) => ({ draft: 'tag-default', review: 'tag-warning', published: 'tag-success', rejected: 'tag-danger' }[s] || 'tag-default')
const formatTime = (t) => {
  if (!t) return ''
  const d = new Date(t)
  return d.toLocaleDateString('zh-CN') + ' ' + d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>

<style scoped>
.content-production {
  max-width: 1300px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.toolbar-right {
  display: flex;
  gap: 8px;
}

.generate-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-row {
  display: flex;
  gap: 14px;
}

.form-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.form-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
}

.cell-clamp {
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
  max-width: 750px;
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

.content-section {
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-light);
}

.content-section h4 {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  margin-bottom: 8px;
}

.content-display {
  position: relative;
}

.content-display p {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
}

.content-display .btn {
  position: absolute;
  top: 0;
  right: 0;
}

.html-preview {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
  max-height: 300px;
  overflow-y: auto;
  padding: 12px;
  background: var(--bg-page);
  border-radius: var(--radius-md);
  border: 1px solid var(--border-light);
}

.html-preview :deep(h1), .html-preview :deep(h2), .html-preview :deep(h3) {
  margin: 8px 0 4px;
}

.html-preview :deep(p) { margin: 4px 0; }
.html-preview :deep(table) { font-size: 12px; }
.html-preview :deep(td), .html-preview :deep(th) { padding: 4px 8px; }

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.selling-list {
  padding-left: 18px;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-primary);
}

.edit-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}
</style>
