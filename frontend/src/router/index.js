import { createRouter, createWebHistory } from 'vue-router'
import { routes } from './routes'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  const authStore = useAuthStore()
  if (!authStore.isAuthenticated) authStore.restore()

  const requiresAuth = to.matched.some((record) => record.meta?.requiresAuth)
  const isPublic = to.meta?.public

  if (!authStore.isAuthenticated && requiresAuth) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (authStore.isAuthenticated && isPublic && !to.meta?.allowAuthenticatedPublic) {
    return authStore.homePath
  }

  const roles = to.meta?.roles ?? []
  if (roles.length && !roles.includes(authStore.role)) {
    return authStore.homePath
  }

  return true
})

router.afterEach((to) => {
  const title = to.meta?.title
  document.title = title ? `${title} · MedBuddy` : 'MedBuddy'
})

export default router
