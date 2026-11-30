// 画面のパスの定義（本番環境の詳細画面を含む）と、ログインしていないときのログイン画面への移動。
import { createRouter, createWebHistory } from 'vue-router'

import { loadSession, session, setUnauthorizedHandler } from './api'
import EnvironmentCreateView from './views/EnvironmentCreateView.vue'
import EnvironmentDetailView from './views/EnvironmentDetailView.vue'
import EnvironmentListView from './views/EnvironmentListView.vue'
import LoginView from './views/LoginView.vue'
import PersonalSettingsView from './views/PersonalSettingsView.vue'
import ProductionDetailView from './views/ProductionDetailView.vue'
import UserAdminView from './views/UserAdminView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/environments' },
    { path: '/login', component: LoginView },
    { path: '/environments', component: EnvironmentListView },
    { path: '/environments/new', component: EnvironmentCreateView },
    { path: '/environments/:id', component: EnvironmentDetailView },
    { path: '/environments/:id/production', component: ProductionDetailView },
    { path: '/settings', component: PersonalSettingsView },
    { path: '/users', component: UserAdminView, meta: { adminOnly: true } },
    { path: '/:pathMatch(.*)*', redirect: '/environments' },
  ],
})

router.beforeEach(async (to) => {
  if (to.path === '/login') {
    return true
  }
  // ログインの状態が分からないときは、基盤に確かめる
  if (!session.user) {
    try {
      await loadSession()
    } catch {
      // 基盤に届かないときは、ログイン画面で扱う
      session.user = null
    }
  }
  if (!session.user) {
    return { path: '/login', query: { next: to.fullPath } }
  }
  // 管理者だけの画面を管理者でない利用者が開いたら、環境の一覧画面へ戻す
  if (to.meta.adminOnly && session.user.role !== 'admin') {
    return { path: '/environments' }
  }
  return true
})

// 画面を使っている途中でログインが切れたら、今のパスを戻り先にしてログイン画面へ移す
setUnauthorizedHandler(() => {
  const current = router.currentRoute.value
  if (current.path !== '/login') {
    void router.push({ path: '/login', query: { next: current.fullPath } })
  }
})
