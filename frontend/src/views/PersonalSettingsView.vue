<script setup lang="ts">
// 個人設定画面。接続設定（AI と Git）の登録と、自分のパスワードの変更。
import { computed, onMounted, reactive, ref } from 'vue'

import {
  changePassword,
  getConnectionSettings,
  saveConnectionSettings,
  shownError,
  type ConnectionSettings,
  type ConnectionSettingsInput,
  type ShownError,
} from '../api'

// ---- 接続設定 ----

/** 入力欄に結びつくエラーを、その欄の下に出せる項目。 */
const SETTINGS_FIELDS = [
  'ai_mode',
  'ai_base_url',
  'ai_key',
  'ai_model',
  'git_kind',
  'git_host',
  'git_token',
  'git_user_name',
  'git_user_email',
]

const form = reactive<ConnectionSettingsInput>({
  ai_mode: '',
  ai_base_url: '',
  ai_key: '',
  ai_model: '',
  git_kind: '',
  git_host: '',
  git_token: '',
  git_user_name: '',
  git_user_email: '',
})
const aiKeyMasked = ref('')
const gitTokenMasked = ref('')
/** 「登録済みのアクセストークンを消す」のチェック。 */
const clearGitToken = ref(false)
/** GitHub のホスト名（入力させず、この値に決まる）。 */
const GITHUB_HOST = 'github.com'

/** 種類が GitLab か GitHub か（Git を使うか）。 */
const usesGit = computed(() => form.git_kind === 'gitlab' || form.git_kind === 'github')
/** 「登録済みのアクセストークンを消す」を出すか（Git を使い、登録済みのトークンがあるとき）。 */
const showClearToken = computed(() => usesGit.value && gitTokenMasked.value !== '')
/** トークンが無いときの説明を出すか。 */
const showTokenMissing = computed(
  () => usesGit.value && ((gitTokenMasked.value === '' && form.git_token === '') || clearGitToken.value),
)
const settingsError = ref<ShownError | null>(null)
const settingsSaved = ref(false)
const saving = ref(false)

/** 登録済みの内容を入力欄に入れる。キーとトークンの入力欄は空にする（空のまま保存すると登録済みの値を変えない）。 */
function apply(settings: ConnectionSettings): void {
  form.ai_mode = settings.ai_mode
  form.ai_base_url = settings.ai_base_url
  form.ai_key = ''
  form.ai_model = settings.ai_model
  form.git_kind = settings.git_kind
  // GitHub のホスト名は github.com に決まるので、入力欄（GitLab のときだけ出す）には入れない
  form.git_host = settings.git_kind === 'gitlab' ? settings.git_host : ''
  form.git_token = ''
  form.git_user_name = settings.git_user_name
  form.git_user_email = settings.git_user_email
  aiKeyMasked.value = settings.ai_key_masked
  gitTokenMasked.value = settings.git_token_masked
  clearGitToken.value = false
}

/** その入力欄の下に出すエラー。 */
function fieldError(field: string): string {
  return settingsError.value?.field === field ? settingsError.value.message : ''
}

/** 入力欄に結びつかないエラー（区画の上に出す）。 */
function topError(): string {
  const error = settingsError.value
  if (!error) {
    return ''
  }
  return error.field && SETTINGS_FIELDS.includes(error.field) ? '' : error.message
}

async function load(): Promise<void> {
  try {
    apply(await getConnectionSettings())
  } catch (error) {
    settingsError.value = shownError(error)
  }
}

async function onSave(): Promise<void> {
  if (saving.value) {
    return
  }
  saving.value = true
  settingsError.value = null
  settingsSaved.value = false
  try {
    // ホスト名は GitLab のときだけ送る。トークンは入力欄の値をそのまま送り、消す指定はチェックの値を送る
    apply(
      await saveConnectionSettings({
        ...form,
        git_host: form.git_kind === 'gitlab' ? form.git_host : '',
        clear_git_token: showClearToken.value && clearGitToken.value,
      }),
    )
    settingsSaved.value = true
  } catch (error) {
    settingsError.value = shownError(error)
  } finally {
    saving.value = false
  }
}

// ---- パスワードの変更 ----

const currentPassword = ref('')
const newPassword = ref('')
const passwordError = ref<ShownError | null>(null)
const passwordSaved = ref(false)
const changingPassword = ref(false)

/** パスワードの変更のエラーを出す場所。入力欄に結びつくものはその欄の下、それ以外は区画の上。 */
function passwordErrorAt(place: 'top' | 'current_password' | 'new_password'): string {
  const error = passwordError.value
  if (!error) {
    return ''
  }
  const field = error.field === 'current_password' || error.field === 'new_password' ? error.field : 'top'
  return field === place ? error.message : ''
}

async function onChangePassword(): Promise<void> {
  if (changingPassword.value) {
    return
  }
  changingPassword.value = true
  passwordError.value = null
  passwordSaved.value = false
  try {
    await changePassword(currentPassword.value, newPassword.value)
    currentPassword.value = ''
    newPassword.value = ''
    passwordSaved.value = true
  } catch (error) {
    passwordError.value = shownError(error)
  } finally {
    changingPassword.value = false
  }
}

onMounted(() => void load())
</script>

<template>
  <div>
    <v-card class="section" variant="outlined">
      <v-card-title>接続設定</v-card-title>
      <v-card-text>
        <form @submit.prevent="onSave">
          <v-alert
            v-if="topError()"
            class="mb-4"
            color="error"
            variant="tonal"
            density="compact"
            data-testid="settings-error"
          >
            {{ topError() }}
          </v-alert>

          <h3 class="group-title">AI</h3>
          <fieldset class="group section">
            <legend class="inline-label">接続方式</legend>
            <label class="choice">
              <input
                v-model="form.ai_mode"
                type="radio"
                name="ai-mode"
                value="endpoint"
                data-testid="settings-ai-mode-endpoint"
              />
              <span>接続先の URL とキーを指定する</span>
            </label>
            <label class="choice">
              <input
                v-model="form.ai_mode"
                type="radio"
                name="ai-mode"
                value="subscription"
                data-testid="settings-ai-mode-subscription"
              />
              <span>月額契約のログインを使う（環境の画面でログインする）</span>
            </label>
            <div v-if="fieldError('ai_mode')" class="field-error" data-testid="settings-error-ai_mode">
              {{ fieldError('ai_mode') }}
            </div>
          </fieldset>

          <div class="form-field">
            <label for="settings-ai-base-url">接続先の URL（接続先を指定する方式のとき）</label>
            <input
              id="settings-ai-base-url"
              v-model="form.ai_base_url"
              class="text-input"
              type="text"
              autocomplete="off"
              placeholder="https://"
              data-testid="settings-ai-base-url"
            />
            <div v-if="fieldError('ai_base_url')" class="field-error" data-testid="settings-error-ai_base_url">
              {{ fieldError('ai_base_url') }}
            </div>
          </div>

          <div class="form-field">
            <label for="settings-ai-key">キー（接続先を指定する方式のとき。空のまま保存すると登録済みの値を変えません）</label>
            <input
              id="settings-ai-key"
              v-model="form.ai_key"
              class="text-input"
              type="password"
              autocomplete="new-password"
              data-testid="settings-ai-key"
            />
            <div v-if="aiKeyMasked" class="muted" data-testid="settings-ai-key-masked">登録済み: {{ aiKeyMasked }}</div>
            <div v-if="fieldError('ai_key')" class="field-error" data-testid="settings-error-ai_key">
              {{ fieldError('ai_key') }}
            </div>
          </div>

          <div class="form-field">
            <label for="settings-ai-model">モデル名（空でもよい）</label>
            <input
              id="settings-ai-model"
              v-model="form.ai_model"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="settings-ai-model"
            />
            <div v-if="fieldError('ai_model')" class="field-error" data-testid="settings-error-ai_model">
              {{ fieldError('ai_model') }}
            </div>
          </div>

          <h3 class="group-title">Git</h3>
          <div class="form-field">
            <label for="settings-git-kind">種類</label>
            <select id="settings-git-kind" v-model="form.git_kind" class="select-input" data-testid="settings-git-kind">
              <option value="">使わない</option>
              <option value="gitlab">GitLab</option>
              <option value="github">GitHub</option>
            </select>
            <div v-if="fieldError('git_kind')" class="field-error" data-testid="settings-error-git_kind">
              {{ fieldError('git_kind') }}
            </div>
          </div>

          <div v-if="form.git_kind === 'gitlab'" class="form-field">
            <label for="settings-git-host">ホスト名</label>
            <input
              id="settings-git-host"
              v-model="form.git_host"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="settings-git-host"
            />
            <div v-if="fieldError('git_host')" class="field-error" data-testid="settings-error-git_host">
              {{ fieldError('git_host') }}
            </div>
          </div>
          <div v-else-if="form.git_kind === 'github'" class="form-field" data-testid="settings-git-host-fixed">
            ホスト名: {{ GITHUB_HOST }}
            <div v-if="fieldError('git_host')" class="field-error" data-testid="settings-error-git_host">
              {{ fieldError('git_host') }}
            </div>
          </div>

          <template v-if="usesGit">
            <div class="form-field">
              <label for="settings-git-token">アクセストークン（任意）</label>
              <input
                id="settings-git-token"
                v-model="form.git_token"
                class="text-input"
                type="password"
                autocomplete="new-password"
                data-testid="settings-git-token"
              />
              <span v-if="gitTokenMasked" class="muted" data-testid="settings-git-token-masked">
                （登録済み {{ gitTokenMasked }}）
              </span>
              <div v-if="showTokenMissing" class="muted" data-testid="settings-git-token-missing">
                アクセストークンが無いと、非公開のリポジトリの読み書きと、gh / glab でのリポジトリやプルリクエストの作成ができません
              </div>
              <div v-if="fieldError('git_token')" class="field-error" data-testid="settings-error-git_token">
                {{ fieldError('git_token') }}
              </div>
            </div>

            <div v-if="showClearToken" class="form-field">
              <label class="choice">
                <input v-model="clearGitToken" type="checkbox" data-testid="settings-git-clear-token" />
                <span>登録済みのアクセストークンを消す</span>
              </label>
            </div>

            <div class="form-field">
              <label for="settings-git-user-name">名前（コミットに記録する名前）</label>
              <input
                id="settings-git-user-name"
                v-model="form.git_user_name"
                class="text-input"
                type="text"
                autocomplete="off"
                data-testid="settings-git-user-name"
              />
              <div v-if="fieldError('git_user_name')" class="field-error" data-testid="settings-error-git_user_name">
                {{ fieldError('git_user_name') }}
              </div>
            </div>
          </template>

          <div v-if="usesGit || fieldError('git_user_email')" class="form-field">
            <template v-if="usesGit">
              <label for="settings-git-user-email">メールアドレス（コミットに記録するメールアドレス）</label>
              <input
                id="settings-git-user-email"
                v-model="form.git_user_email"
                class="text-input"
                type="text"
                autocomplete="off"
                data-testid="settings-git-user-email"
              />
            </template>
            <div class="muted" data-testid="settings-email-notice">通知のメールの宛先にもなります</div>
            <div v-if="fieldError('git_user_email')" class="field-error" data-testid="settings-error-git_user_email">
              {{ fieldError('git_user_email') }}
            </div>
          </div>

          <div class="inline-form">
            <v-btn type="submit" color="primary" :disabled="saving" data-testid="settings-save">保存</v-btn>
            <span v-if="settingsSaved" class="saved" data-testid="settings-saved">保存しました</span>
          </div>
        </form>
      </v-card-text>
    </v-card>

    <v-card class="section" variant="outlined">
      <v-card-title>パスワードの変更</v-card-title>
      <v-card-text>
        <form @submit.prevent="onChangePassword">
          <v-alert
            v-if="passwordErrorAt('top')"
            class="mb-4"
            color="error"
            variant="tonal"
            density="compact"
            data-testid="password-error"
          >
            {{ passwordErrorAt('top') }}
          </v-alert>

          <div class="form-field">
            <label for="password-current">今のパスワード</label>
            <input
              id="password-current"
              v-model="currentPassword"
              class="text-input"
              type="password"
              autocomplete="current-password"
              data-testid="password-current"
            />
            <div v-if="passwordErrorAt('current_password')" class="field-error" data-testid="password-error">
              {{ passwordErrorAt('current_password') }}
            </div>
          </div>

          <div class="form-field">
            <label for="password-new">新しいパスワード（8 文字以上）</label>
            <input
              id="password-new"
              v-model="newPassword"
              class="text-input"
              type="password"
              autocomplete="new-password"
              data-testid="password-new"
            />
            <div v-if="passwordErrorAt('new_password')" class="field-error" data-testid="password-error">
              {{ passwordErrorAt('new_password') }}
            </div>
          </div>

          <div class="inline-form">
            <v-btn type="submit" color="primary" :disabled="changingPassword" data-testid="password-submit">
              パスワードを変える
            </v-btn>
            <span v-if="passwordSaved" class="saved" data-testid="password-saved">パスワードを変えました</span>
          </div>
        </form>
      </v-card-text>
    </v-card>
  </div>
</template>

<style scoped>
.group-title {
  font-size: 1rem;
  margin: 8px 0 10px;
}

.group {
  border: none;
  padding: 0;
}
</style>
