<script setup lang="ts">
// ログイン画面。成功したら、URL の next に戻り先があればそこへ、無ければ環境の一覧画面へ進む。
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { login, shownError } from '../api'

const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const errorMessage = ref('')
const submitting = ref(false)

/** ログインの後の移り先を決めて移る。 */
async function goNext(): Promise<void> {
  const raw = route.query.next
  const next = typeof raw === 'string' ? raw : ''

  // 同じホスト名の絶対 URL（公開アプリの URL。別のポートのことがある）なら、ブラウザーごと移る
  if (/^https?:\/\//i.test(next)) {
    try {
      const url = new URL(next)
      if (url.hostname === window.location.hostname) {
        window.location.href = url.href
        return
      }
    } catch {
      // URL として読めないものは、戻り先として使わない
    }
    await router.push('/environments')
    return
  }
  // 画面のパスなら、そのパスへ移る（「//」で始まるものは別のホストを指すので使わない）
  if (next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/\\') && !next.startsWith('/login')) {
    await router.push(next)
    return
  }
  await router.push('/environments')
}

async function onSubmit(): Promise<void> {
  if (submitting.value) {
    return
  }
  submitting.value = true
  errorMessage.value = ''
  try {
    await login(username.value, password.value)
    await goNext()
  } catch (error) {
    errorMessage.value = shownError(error).message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <v-card class="login-card" variant="outlined">
    <v-card-title>ログイン</v-card-title>
    <v-card-text>
      <form @submit.prevent="onSubmit">
        <v-alert
          v-if="errorMessage"
          class="mb-4"
          color="error"
          variant="tonal"
          density="compact"
          data-testid="login-error"
        >
          {{ errorMessage }}
        </v-alert>
        <div class="form-field">
          <label for="login-username">ユーザー名</label>
          <input
            id="login-username"
            v-model="username"
            class="text-input"
            type="text"
            autocomplete="username"
            data-testid="login-username"
          />
        </div>
        <div class="form-field">
          <label for="login-password">パスワード</label>
          <input
            id="login-password"
            v-model="password"
            class="text-input"
            type="password"
            autocomplete="current-password"
            data-testid="login-password"
          />
        </div>
        <v-btn type="submit" color="primary" :disabled="submitting" data-testid="login-submit">ログイン</v-btn>
      </form>
    </v-card-text>
  </v-card>
</template>

<style scoped>
.login-card {
  max-width: 420px;
  margin: 40px auto 0;
}
</style>
