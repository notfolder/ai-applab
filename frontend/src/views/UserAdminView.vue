<script setup lang="ts">
// 利用者の管理画面。管理者が、利用者の一覧を見て、登録・無効化・有効化・パスワードの再設定を行う。
import { onMounted, reactive, ref } from 'vue'

import {
  disableUser,
  enableUser,
  listUsers,
  registerUser,
  resetUserPassword,
  shownError,
  type ShownError,
  type User,
} from '../api'

const users = ref<User[]>([])
// 一覧の取得、無効化、有効化のエラー（画面の上に出す）
const usersError = ref('')
const usersMessage = ref('')

async function reload(): Promise<void> {
  try {
    users.value = await listUsers()
  } catch (error) {
    usersError.value = shownError(error).message
  }
}

function roleLabel(role: string): string {
  return role === 'admin' ? '管理者' : '利用者'
}

async function onToggle(action: (userId: number) => Promise<unknown>, user: User): Promise<void> {
  usersError.value = ''
  usersMessage.value = ''
  try {
    await action(user.id)
  } catch (error) {
    usersError.value = shownError(error).message
  }
  await reload()
}

// ---- 登録 ----

const NEW_FIELDS = ['username', 'display_name', 'password'] as const
type NewField = (typeof NEW_FIELDS)[number]

const newUser = reactive({ username: '', display_name: '', password: '', is_admin: false })
const newError = ref<ShownError | null>(null)
const registering = ref(false)

/** 登録のエラーを出す場所。入力欄に結びつくものはその欄の下、それ以外は区画の上。 */
function newErrorAt(place: 'top' | NewField): string {
  const error = newError.value
  if (!error) {
    return ''
  }
  const field = NEW_FIELDS.find((name) => name === error.field) ?? 'top'
  return field === place ? error.message : ''
}

async function onRegister(): Promise<void> {
  if (registering.value) {
    return
  }
  registering.value = true
  newError.value = null
  usersMessage.value = ''
  try {
    await registerUser({ ...newUser })
    newUser.username = ''
    newUser.display_name = ''
    newUser.password = ''
    newUser.is_admin = false
    await reload()
  } catch (error) {
    newError.value = shownError(error)
  } finally {
    registering.value = false
  }
}

// ---- パスワードの再設定 ----

const resetDialog = ref(false)
const resetTarget = ref<User | null>(null)
const resetPassword = ref('')
const resetError = ref('')
const resetting = ref(false)

function openResetDialog(user: User): void {
  resetTarget.value = user
  resetPassword.value = ''
  resetError.value = ''
  resetDialog.value = true
}

async function confirmReset(): Promise<void> {
  const target = resetTarget.value
  if (!target || resetting.value) {
    return
  }
  resetting.value = true
  resetError.value = ''
  usersMessage.value = ''
  try {
    await resetUserPassword(target.id, resetPassword.value)
    resetDialog.value = false
    usersMessage.value = `${target.username} のパスワードを再設定しました`
  } catch (error) {
    resetError.value = shownError(error).message
  } finally {
    resetting.value = false
  }
}

onMounted(() => void reload())
</script>

<template>
  <div>
    <v-alert v-if="usersError" class="section" color="error" variant="tonal" density="compact" data-testid="users-error">
      {{ usersError }}
    </v-alert>
    <v-alert
      v-if="usersMessage"
      class="section"
      color="success"
      variant="tonal"
      density="compact"
      data-testid="users-message"
    >
      {{ usersMessage }}
    </v-alert>

    <v-card class="section" variant="outlined">
      <v-card-title>利用者</v-card-title>
      <v-card-text>
        <v-table>
          <thead>
            <tr>
              <th>ユーザー名</th>
              <th>表示名</th>
              <th>役割</th>
              <th>状態</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id" :data-testid="`user-row-${user.username}`">
              <td>{{ user.username }}</td>
              <td>{{ user.display_name }}</td>
              <td data-testid="user-role">{{ roleLabel(user.role) }}</td>
              <td data-testid="user-active">{{ user.is_active ? '有効' : '無効' }}</td>
              <td>
                <div class="actions">
                  <v-btn
                    v-if="user.is_active"
                    size="small"
                    variant="outlined"
                    color="error"
                    data-testid="user-disable"
                    @click="onToggle(disableUser, user)"
                  >
                    無効化
                  </v-btn>
                  <v-btn v-else size="small" variant="outlined" data-testid="user-enable" @click="onToggle(enableUser, user)">
                    有効化
                  </v-btn>
                  <v-btn size="small" variant="outlined" data-testid="user-reset" @click="openResetDialog(user)">
                    パスワードの再設定
                  </v-btn>
                </div>
              </td>
            </tr>
          </tbody>
        </v-table>
      </v-card-text>
    </v-card>

    <v-card class="section" variant="outlined">
      <v-card-title>利用者の登録</v-card-title>
      <v-card-text>
        <form @submit.prevent="onRegister">
          <v-alert
            v-if="newErrorAt('top')"
            class="mb-4"
            color="error"
            variant="tonal"
            density="compact"
            data-testid="new-error"
          >
            {{ newErrorAt('top') }}
          </v-alert>

          <div class="form-field">
            <label for="new-username">ユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字）</label>
            <input
              id="new-username"
              v-model="newUser.username"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="new-username"
            />
            <div v-if="newErrorAt('username')" class="field-error" data-testid="new-error">
              {{ newErrorAt('username') }}
            </div>
          </div>

          <div class="form-field">
            <label for="new-display-name">表示名（1〜50 文字）</label>
            <input
              id="new-display-name"
              v-model="newUser.display_name"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="new-display-name"
            />
            <div v-if="newErrorAt('display_name')" class="field-error" data-testid="new-error">
              {{ newErrorAt('display_name') }}
            </div>
          </div>

          <div class="form-field">
            <label for="new-password">仮のパスワード（8 文字以上）</label>
            <input
              id="new-password"
              v-model="newUser.password"
              class="text-input"
              type="password"
              autocomplete="new-password"
              data-testid="new-password"
            />
            <div v-if="newErrorAt('password')" class="field-error" data-testid="new-error">
              {{ newErrorAt('password') }}
            </div>
          </div>

          <label class="choice section">
            <input v-model="newUser.is_admin" type="checkbox" data-testid="new-is-admin" />
            <span>管理者にする</span>
          </label>

          <v-btn type="submit" color="primary" :disabled="registering" data-testid="new-submit">登録</v-btn>
        </form>
      </v-card-text>
    </v-card>

    <v-dialog v-model="resetDialog" max-width="480">
      <v-card data-testid="reset-dialog">
        <v-card-title>{{ resetTarget?.username }} のパスワードを再設定します</v-card-title>
        <v-card-text>
          <div class="form-field">
            <label for="reset-password">新しい仮のパスワード（8 文字以上）</label>
            <input
              id="reset-password"
              v-model="resetPassword"
              class="text-input"
              type="password"
              autocomplete="new-password"
              data-testid="reset-password-input"
              @keydown.enter.prevent="confirmReset"
            />
            <div v-if="resetError" class="field-error" data-testid="reset-error">{{ resetError }}</div>
          </div>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" data-testid="reset-cancel" @click="resetDialog = false">やめる</v-btn>
          <v-btn color="primary" variant="flat" :disabled="resetting" data-testid="reset-confirm" @click="confirmReset">
            再設定する
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<style scoped>
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 0;
}
</style>
