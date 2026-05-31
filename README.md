# 电商零售AI智能赋能系统

基于 **LangGraph + DeepSeek 大模型 + RAG** 的电商零售AI智能赋能系统，实现三大核心能力：
- **AI智能导购** - 多轮互动选品推荐
- **AI售后工单智能处理** - 自动分类处理 + 人工兜底
- **AI商品内容自动化生产** - 流水线式批量生成

## 技术架构

```
用户层 → Vue3前端 → Redis(实时对话缓存) → LangGraph编排引擎(DeepSeek RAG) → MySQL(持久化)
```

| 层级 | 技术栈 |
|------|--------|
| 前端 | Vue3 + Vite + Vue Router + Axios |
| 后端 | Python FastAPI |
| AI引擎 | LangGraph + DeepSeek Chat API |
| 缓存 | Redis (会话/对话实时缓存) |
| 数据库 | MySQL 8.0 |
| 认证 | JWT Token + Redis 缓存 |

## 快速开始

### 环境要求
- Python 3.10+
- Node.js 18+
- MySQL 8.0
- Redis 6.0+

### 1. 启动后端

```bash
cd backend
pip install -r requirements.txt
python app.py
# 或双击 start_backend.bat
```

后端服务运行在 `http://127.0.0.1:8000`
API文档: `http://127.0.0.1:8000/api/docs`

### 2. 初始化演示数据（可选）

```bash
cd backend
python seed_data.py
```

### 3. 启动前端

```bash
cd frontend
npm install
npm run dev
# 或双击 start_frontend.bat
```

前端页面运行在 `http://localhost:5173`

### 4. 一键启动

双击 `start_all.bat` 同时启动前后端。

## 默认账号

| 用户名 | 密码 | 权限 |
|--------|------|------|
| admin | 123456 | 系统管理员（全量权限） |

## 项目结构

```
Ai电商客服/
├── backend/                     # 后端服务
│   ├── app.py                  # FastAPI 入口
│   ├── config.py               # 全局配置（密钥、数据库、Redis）
│   ├── seed_data.py            # 种子数据初始化
│   ├── requirements.txt        # Python 依赖
│   ├── models/                 # 数据模型（SQLAlchemy）
│   │   ├── database.py         # 数据库引擎
│   │   ├── user.py             # 用户/偏好模型
│   │   ├── product.py          # 商品/品类模型
│   │   ├── ticket.py           # 工单/日志模型
│   │   └── content.py          # 内容/修改记录模型
│   ├── routes/                 # API 路由
│   │   ├── auth.py             # 登录认证
│   │   ├── chat.py             # 智能导购对话
│   │   ├── ticket.py           # 售后工单管理
│   │   └── content.py          # 内容生产管理
│   ├── langgraph_workflows/    # AI 工作流引擎
│   │   ├── shopping_guide.py   # 智能导购工作流
│   │   ├── ticket_processor.py # 工单处理工作流
│   │   └── content_generator.py# 内容生成工作流
│   └── services/               # 基础服务
│       ├── redis_service.py    # Redis 服务
│       └── deepseek_service.py # DeepSeek API 服务
├── frontend/                    # 前端项目
│   ├── src/
│   │   ├── views/              # 页面视图
│   │   │   ├── Login.vue       # 登录页（去AI化设计）
│   │   │   ├── Layout.vue      # 主布局（侧边栏导航）
│   │   │   ├── Dashboard.vue   # 工作台首页
│   │   │   ├── ShoppingGuide.vue   # AI智能导购页
│   │   │   ├── TicketManagement.vue# 售后工单管理页
│   │   │   └── ContentProduction.vue# 内容生产页
│   │   ├── router/index.js     # 路由配置+权限守卫
│   │   ├── api/index.js        # API 请求封装
│   │   └── styles/global.css   # 全局样式（去AI化商务风格）
│   └── vite.config.js
├── start_backend.bat
├── start_frontend.bat
├── start_all.bat
└── README.md
```

## 核心功能说明

### 模块一：AI智能导购
- 用户偏好智能识别（多轮对话迭代提取）
- 动态分支推荐（平价/高端/小众/功能/颜值分支）
- 商品智能匹配排序
- 商品问答与解惑（RAG知识库）

### 模块二：AI售后工单智能处理
- 工单智能分类（咨询/退换货/投诉 + 细分子类）
- 普通工单AI自动闭环处理
- 高风险工单自动拦截 + 人工介入
- 全流程操作日志溯源

### 模块三：AI商品内容自动化生产
- 流水线式生成：关键词提炼 → 标题生成 → 详情页文案 → 合规校验 → 优化润色
- 合规自动校验（极限词/虚假宣传/敏感内容过滤）
- 未通过自动迭代重写（最多3轮）
- 支持单商品和批量生成

### 模块四：系统后台登录模块
- 固定管理员账号登录
- JWT Token + Redis 会话保持
- 未登录自动拦截跳转
- 全局去AI化简约商务UI设计

## 配置说明

敏感信息通过环境变量配置，**严禁硬编码密钥密码**。

1. 复制 `.env.example` 为 `.env`
2. 填入真实的 API Key、数据库密码等
3. `.env` 已加入 `.gitignore`，不会被提交到仓库

```bash
cp .env.example .env
# 编辑 .env 填入真实值
```

所有配置项见 `.env.example` 模板文件。
