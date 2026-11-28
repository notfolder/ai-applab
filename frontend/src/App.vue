<script setup lang="ts">
// 画面の枠。上部の帯（利用者の名前と、各画面への入口）と、画面の差し込み口。
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { logout, session } from './api'

const route = useRoute()
const router = useRouter()

// ログイン画面では、入口のボタンを出さない
const showNavigation = computed(() => session.user !== null && route.path !== '/login')
const isAdmin = computed(() => session.user?.role === 'admin')

async function onLogout(): Promise<void> {
  try {
    await logout()
  } catch {
    // ログアウトの通信に失敗しても、ログイン画面へ移す
    session.user = null
  }
  await router.push('/login')
}
</script>

<template>
  <v-app>
    <v-app-bar color="primary" density="comfortable" flat>
      <v-app-bar-title>AI アプリ開発環境</v-app-bar-title>
      <template v-if="showNavigation">
        <v-spacer />
        <span class="current-user" data-testid="current-user">{{ session.user?.display_name }}</span>
        <v-btn variant="text" to="/environments" data-testid="nav-environments">環境</v-btn>
        <v-btn variant="text" to="/settings" data-testid="nav-settings">個人設定</v-btn>
        <v-btn v-if="isAdmin" variant="text" to="/users" data-testid="nav-users">利用者の管理</v-btn>
        <v-btn variant="text" data-testid="nav-logout" @click="onLogout">ログアウト</v-btn>
      </template>
    </v-app-bar>
    <v-main>
      <v-container class="page">
        <router-view />
      </v-container>
    </v-main>
  </v-app>
</template>

<style>
/* すべての画面で使う、入力欄とエラーの見た目 */
.page {
  max-width: 1100px;
}

.current-user {
  margin-right: 12px;
  font-weight: 500;
}

.section {
  margin-bottom: 20px;
}

.form-field {
  display: flex;
  flex-direction: column;
  margin-bottom: 14px;
  max-width: 480px;
}

.form-field > label,
.inline-label {
  font-size: 0.85rem;
  color: #555;
  margin-bottom: 4px;
}

.text-input,
.select-input {
  border: 1px solid #9e9e9e;
  border-radius: 4px;
  padding: 7px 10px;
  background: #fff;
  color: inherit;
  font: inherit;
  min-height: 38px;
}

.select-input {
  appearance: auto;
}

.text-input:focus,
.select-input:focus {
  outline: 2px solid #1867c0;
  outline-offset: -1px;
}

.inline-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.inline-form .text-input {
  width: 180px;
}

.choice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 6px;
  cursor: pointer;
}

.choice input {
  margin-top: 5px;
}

.field-error {
  color: #b00020;
  font-size: 0.85rem;
  margin-top: 4px;
}

.notice {
  color: #8a5300;
  font-size: 0.85rem;
  margin-top: 2px;
}

.saved {
  color: #1b5e20;
  font-size: 0.9rem;
}

.muted {
  color: #666;
  font-size: 0.85rem;
}
</style>
