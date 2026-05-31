import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { title: '系统登录' }
  },
  {
    path: '/',
    component: () => import('../views/Layout.vue'),
    redirect: '/guide',
    children: [
      {
        path: 'guide',
        name: 'ShoppingGuide',
        component: () => import('../views/ShoppingGuide.vue'),
        meta: { title: 'AI智能导购' }
      },
      {
        path: 'tickets',
        name: 'TicketManagement',
        component: () => import('../views/TicketManagement.vue'),
        meta: { title: '售后工单管理' }
      },
      {
        path: 'content',
        name: 'ContentProduction',
        component: () => import('../views/ContentProduction.vue'),
        meta: { title: '商品内容生产' }
      },
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('../views/Dashboard.vue'),
        meta: { title: '工作台' }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫 - 权限拦截
router.beforeEach((to, from, next) => {
  document.title = (to.meta?.title || '电商零售AI智能赋能系统')
  const token = localStorage.getItem('token')
  if (to.path !== '/login' && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    next('/')
  } else {
    next()
  }
})

export default router
