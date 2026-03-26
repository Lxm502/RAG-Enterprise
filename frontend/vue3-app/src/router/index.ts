import { createRouter, createWebHistory, RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

const routes: Array<RouteRecordRaw> = [
  {
    path: '/offline',
    name: 'Offline',
    component: () => import('@/views/Offline.vue'),
    meta: { requiresAuth: false },
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/auth/Login.vue'),
    meta: { requiresAuth: false },
  },
  {
    path: '/no-permission',
    name: 'NoPermission',
    component: () => import('@/views/error/NoPermission.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/',
    component: () => import('@/components/layout/MainLayout.vue'),
    meta: { requiresAuth: true },
    redirect: '/chat',
    children: [
      {
        path: 'chat',
        name: 'Chat',
        component: () => import('@/views/chat/Chat.vue'),
      },
      {
        path: 'document',
        name: 'Document',
        component: () => import('@/views/document/Document.vue'),
        meta: { requiresAuth: true, requiresP3: true },
      },
      {
        path: 'knowledge-base',
        name: 'KnowledgeBase',
        component: () => import('@/views/knowledge-base/KnowledgeBase.vue'),
      },
      {
        path: 'analytics',
        name: 'Analytics',
        component: () => import('@/views/analytics/Analytics.vue'),
      },
      {
        path: 'user-management',
        name: 'UserManagement',
        component: () => import('@/views/user-management/UserManagement.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'settings',
        name: 'Settings',
        component: () => import('@/views/settings/Settings.vue'),
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore()

  authStore.initializeFromStorage()

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next('/login')
  } else if (!to.meta.requiresAuth && authStore.isAuthenticated) {
    next('/')
  } else {
    if (authStore.isAuthenticated && !authStore.permissions) {
      try {
        await authStore.fetchPermissions()
      } catch (error) {
        console.error('Failed to fetch permissions on route navigation:', error)
      }
    }

    if (to.meta.requiresAdmin) {
      if (!authStore.isAdmin && !authStore.isSuperAdmin) {
        ElMessage.error('您没有权限访问此页面')
        next('/no-permission')
        return
      }
    }
    
    if (to.meta.requiresP3) {
      if (!authStore.isP3OrAbove) {
        ElMessage.error('您没有权限访问此页面，需要P3及以上权限')
        next('/no-permission')
        return
      }
    }
    
    next()
  }
})

export default router
