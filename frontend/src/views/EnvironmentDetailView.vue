<script setup lang="ts">
// 環境の詳細画面。警告、公開アプリ、SMB 共有、NAS のマウント（追加と解除）、本番環境の欄。
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  addAppViewer,
  addEnvironmentNasMount,
  createProduction,
  getEnvironment,
  removeEnvironmentNasMount,
  registerApp,
  removeAppViewer,
  removeSharePermission,
  setAppVisibility,
  setSharePermission,
  shownError,
  unpublishApp,
  type EnvironmentDetail,
  type PublishedApp,
  type Visibility,
} from '../api'

/** 作成中か操作の実行中のあいだ、詳細を取り直す間隔（ミリ秒）。 */
const RELOAD_INTERVAL = 3000

const STATE_LABELS: Record<string, string> = {
  creating: '作成中',
  running: '稼働中',
  stopped: '停止中',
  error: 'エラー',
}

const route = useRoute()
const environmentId = Number(route.params.id)

const environment = ref<EnvironmentDetail | null>(null)
const detailError = ref('')

let timer: number | undefined
let unmounted = false

function stateLabel(state: string): string {
  return STATE_LABELS[state] ?? state
}

/** 詳細を取り直す。作成中か操作の実行中なら、3 秒後にもう一度取り直す。 */
async function reload(): Promise<void> {
  window.clearTimeout(timer)
  try {
    environment.value = await getEnvironment(environmentId)
  } catch (error) {
    detailError.value = shownError(error).message
    return
  }
  const production = environment.value.production
  if (!unmounted && (environment.value.state === 'creating' || environment.value.busy || production?.busy)) {
    timer = window.setTimeout(() => void reload(), RELOAD_INTERVAL)
  }
}

// ---- 公開アプリ ----

const appName = ref('')
const appPort = ref('')
const appFormError = ref('')

// 公開アプリごとの「足す人のユーザー名」の入力と、開ける人の操作のエラー
const viewerInputs = reactive<Record<number, string>>({})
const viewerErrors = reactive<Record<number, string>>({})

async function onRegisterApp(): Promise<void> {
  appFormError.value = ''
  try {
    await registerApp(environmentId, appName.value.trim(), String(appPort.value).trim())
    appName.value = ''
    appPort.value = ''
  } catch (error) {
    appFormError.value = shownError(error).message
  }
  await reload()
}

async function onUnpublish(app: PublishedApp): Promise<void> {
  detailError.value = ''
  try {
    await unpublishApp(app.id)
  } catch (error) {
    detailError.value = shownError(error).message
  }
  await reload()
}

async function onChangeVisibility(app: PublishedApp, visibility: Visibility): Promise<void> {
  viewerErrors[app.id] = ''
  try {
    await setAppVisibility(app.id, visibility)
  } catch (error) {
    viewerErrors[app.id] = shownError(error).message
  }
  // 失敗したときも取り直して、ラジオボタンを登録済みの範囲に戻す
  await reload()
}

async function onAddViewer(app: PublishedApp): Promise<void> {
  viewerErrors[app.id] = ''
  try {
    await addAppViewer(app.id, (viewerInputs[app.id] ?? '').trim())
    viewerInputs[app.id] = ''
  } catch (error) {
    viewerErrors[app.id] = shownError(error).message
  }
  await reload()
}

async function onRemoveViewer(app: PublishedApp, username: string): Promise<void> {
  viewerErrors[app.id] = ''
  try {
    await removeAppViewer(app.id, username)
  } catch (error) {
    viewerErrors[app.id] = shownError(error).message
  }
  await reload()
}

// ---- SMB 共有 ----

const shareUser = ref('')
const shareNewPermission = ref('read')
const shareError = ref('')

async function onChangePermission(username: string, event: Event): Promise<void> {
  shareError.value = ''
  try {
    await setSharePermission(environmentId, username, (event.target as HTMLSelectElement).value)
  } catch (error) {
    shareError.value = shownError(error).message
  }
  // 失敗したときも取り直して、選択を登録済みの権限に戻す
  await reload()
}

async function onAddPermission(): Promise<void> {
  shareError.value = ''
  const username = shareUser.value.trim()
  if (!username) {
    shareError.value = 'ユーザー名を入力してください'
    return
  }
  try {
    await setSharePermission(environmentId, username, shareNewPermission.value)
    shareUser.value = ''
  } catch (error) {
    shareError.value = shownError(error).message
  }
  await reload()
}

async function onRemovePermission(username: string): Promise<void> {
  shareError.value = ''
  try {
    await removeSharePermission(environmentId, username)
  } catch (error) {
    shareError.value = shownError(error).message
  }
  await reload()
}

function permissionLabel(permission: string): string {
  return permission === 'write' ? '読み書き' : '読み取りだけ'
}

// ---- NAS のマウント ----

const RECREATE_NOTICE = '環境を作り直します。会話が中断します'
const nasPath = ref('')
const nasTarget = ref('')
const nasReadOnly = ref(false)
const nasError = ref('')
const nasDialog = ref(false)
let nasAction: (() => Promise<void>) | null = null

/** 環境を作り直すことの確認を出し、「作り直す」が押されたら頼む。 */
function confirmRecreate(action: () => Promise<void>): void {
  nasError.value = ''
  nasAction = action
  nasDialog.value = true
}

async function runNasAction(): Promise<void> {
  nasDialog.value = false
  const action = nasAction
  nasAction = null
  if (!action) {
    return
  }
  try {
    await action()
  } catch (error) {
    nasError.value = shownError(error).message
  }
  await reload()
}

function onAddNasMount(): void {
  confirmRecreate(async () => {
    await addEnvironmentNasMount(environmentId, {
      nas_path: nasPath.value.trim(),
      target_path: '/mnt/nas/' + nasTarget.value.trim(),
      read_only: nasReadOnly.value,
    })
    nasPath.value = ''
    nasTarget.value = ''
    nasReadOnly.value = false
  })
}

function onRemoveNasMount(targetPath: string): void {
  confirmRecreate(() => removeEnvironmentNasMount(environmentId, targetPath))
}

// ---- 本番環境 ----

const PRODUCTION_STATE_LABELS: Record<string, string> = {
  creating: '作成中',
  running: '稼働中',
  releasing: 'リリース中',
  rolling_back: '前の版に戻し中',
  changing: '変更中',
  stopped: '停止中',
  startup_failed: '起動しませんでした',
  error: 'エラー',
}
const MONITORING_LABELS: Record<string, string> = {
  up: '動いている',
  down: '止まっている',
  unmonitored: '監視していない',
}
const productionError = ref('')

function productionLabel(): string {
  const production = environment.value?.production
  if (!production) {
    return ''
  }
  const state = PRODUCTION_STATE_LABELS[production.state] ?? production.state
  return `${state}・${MONITORING_LABELS[production.monitoring_state] ?? production.monitoring_state}`
}

async function onCreateProduction(): Promise<void> {
  productionError.value = ''
  try {
    await createProduction(environmentId)
  } catch (error) {
    productionError.value = shownError(error).message
  }
  await reload()
}

onMounted(() => void reload())

onBeforeUnmount(() => {
  unmounted = true
  window.clearTimeout(timer)
})
</script>

<template>
  <div>
    <v-alert v-if="detailError" class="section" color="error" variant="tonal" density="compact" data-testid="detail-error">
      {{ detailError }}
    </v-alert>

    <template v-if="environment">
      <h2 class="section">
        環境 {{ environment.name }}（<span data-testid="detail-state">{{ stateLabel(environment.state) }}</span>）
      </h2>

      <div v-if="environment.error_message" class="field-error section" data-testid="detail-error-message">
        {{ environment.error_message }}
      </div>

      <v-alert
        v-for="(warning, index) in environment.warnings"
        :key="index"
        class="section"
        color="warning"
        variant="tonal"
        density="compact"
        data-testid="detail-warning"
      >
        [警告] {{ warning }}
      </v-alert>

      <!-- 公開アプリ -->
      <v-card class="section" variant="outlined">
        <v-card-title>公開アプリ</v-card-title>
        <v-card-text>
          <form class="inline-form" @submit.prevent="onRegisterApp">
            <label class="inline-label" for="app-name">名前</label>
            <input
              id="app-name"
              v-model="appName"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="app-name-input"
            />
            <label class="inline-label" for="app-port">ポート番号</label>
            <input
              id="app-port"
              v-model="appPort"
              class="text-input port-input"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              data-testid="app-port-input"
            />
            <v-btn type="submit" color="primary" data-testid="app-register">登録</v-btn>
            <span class="muted">（{{ environment.max_apps }} 個まで）</span>
          </form>
          <div v-if="appFormError" class="field-error" data-testid="app-form-error">{{ appFormError }}</div>

          <div v-if="environment.apps.length === 0" class="muted app-empty">公開アプリはありません</div>

          <div v-for="app in environment.apps" :key="app.id" class="app-row" :data-testid="`app-row-${app.name}`">
            <div class="inline-form">
              <strong>{{ app.name }}</strong>
              <span>{{ app.internal_port }}</span>
              <a :href="app.url" target="_blank" rel="noopener" data-testid="app-url">{{ app.url }}</a>
              <v-btn size="small" variant="outlined" color="error" data-testid="app-unpublish" @click="onUnpublish(app)">
                取り下げ
              </v-btn>
            </div>

            <div class="inline-form app-line">
              <span class="inline-label">開ける人:</span>
              <label class="choice">
                <input
                  type="radio"
                  :name="`app-visibility-${app.id}`"
                  value="specified"
                  :checked="app.visibility === 'specified'"
                  data-testid="app-visibility-specified"
                  @change="onChangeVisibility(app, 'specified')"
                />
                <span>指定した人だけ</span>
              </label>
              <label class="choice">
                <input
                  type="radio"
                  :name="`app-visibility-${app.id}`"
                  value="all"
                  :checked="app.visibility === 'all'"
                  data-testid="app-visibility-all"
                  @change="onChangeVisibility(app, 'all')"
                />
                <span>登録者全員</span>
              </label>
            </div>

            <div class="inline-form app-line">
              <span v-for="viewer in app.viewers" :key="viewer.username" class="viewer" :data-testid="`app-viewer-${viewer.username}`">
                <span :title="viewer.display_name">{{ viewer.username }}</span>
                <span v-if="viewer.is_owner">（持ち主）</span>
                <v-btn
                  v-else
                  size="x-small"
                  variant="outlined"
                  :data-testid="`app-viewer-remove-${viewer.username}`"
                  @click="onRemoveViewer(app, viewer.username)"
                >
                  外す
                </v-btn>
              </span>
            </div>

            <form class="inline-form app-line" @submit.prevent="onAddViewer(app)">
              <label class="inline-label" :for="`app-viewer-input-${app.id}`">ユーザー名</label>
              <input
                :id="`app-viewer-input-${app.id}`"
                v-model="viewerInputs[app.id]"
                class="text-input"
                type="text"
                autocomplete="off"
                data-testid="app-viewer-input"
              />
              <v-btn type="submit" size="small" variant="outlined" data-testid="app-viewer-add">足す</v-btn>
            </form>
            <div v-if="viewerErrors[app.id]" class="field-error" data-testid="app-viewer-error">
              {{ viewerErrors[app.id] }}
            </div>
          </div>
        </v-card-text>
      </v-card>

      <!-- SMB 共有 -->
      <v-card class="section" variant="outlined">
        <v-card-title>SMB 共有</v-card-title>
        <v-card-text>
          <p class="section">
            接続先: <code data-testid="share-path">{{ environment.share.path }}</code>
          </p>

          <div
            v-for="permission in environment.share.permissions"
            :key="permission.username"
            class="inline-form share-row"
            :data-testid="`share-row-${permission.username}`"
          >
            <span class="share-user" :title="permission.display_name">
              {{ permission.username }}<span v-if="permission.is_owner">（持ち主）</span>
            </span>
            <span v-if="permission.is_owner">{{ permissionLabel(permission.permission) }}</span>
            <template v-else>
              <select
                class="select-input"
                :value="permission.permission"
                :data-testid="`share-permission-${permission.username}`"
                @change="onChangePermission(permission.username, $event)"
              >
                <option value="read">読み取りだけ</option>
                <option value="write">読み書き</option>
              </select>
              <v-btn
                size="small"
                variant="outlined"
                :data-testid="`share-remove-${permission.username}`"
                @click="onRemovePermission(permission.username)"
              >
                外す
              </v-btn>
            </template>
          </div>

          <form class="inline-form share-add" @submit.prevent="onAddPermission">
            <label class="inline-label" for="share-user">ユーザー名</label>
            <input
              id="share-user"
              v-model="shareUser"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="share-user-input"
            />
            <select v-model="shareNewPermission" class="select-input" data-testid="share-new-permission">
              <option value="read">読み取りだけ</option>
              <option value="write">読み書き</option>
            </select>
            <v-btn type="submit" size="small" variant="outlined" data-testid="share-add">足す</v-btn>
          </form>
          <div v-if="shareError" class="field-error" data-testid="share-error">{{ shareError }}</div>
        </v-card-text>
      </v-card>

      <!-- NAS のマウント -->
      <v-card class="section" variant="outlined">
        <v-card-title>NAS のマウント</v-card-title>
        <v-card-text>
          <div v-if="environment.nas_mounts.length === 0" class="muted">マウントはありません</div>
          <div v-for="mount in environment.nas_mounts" :key="mount.target_path" class="inline-form" data-testid="nas-row">
            <code>{{ mount.nas_path }}</code>
            <span>-&gt;</span>
            <code>{{ mount.target_path }}</code>
            <span>{{ mount.read_only ? '読み取りだけ' : '読み書き' }}</span>
            <v-btn size="small" variant="outlined" data-testid="nas-remove" @click="onRemoveNasMount(mount.target_path)">
              外す
            </v-btn>
          </div>
          <form class="inline-form nas-add" @submit.prevent="onAddNasMount">
            <label class="inline-label" for="nas-path">NAS 側のフォルダ</label>
            <input id="nas-path" v-model="nasPath" class="text-input" type="text" autocomplete="off" data-testid="nas-path-input" />
            <label class="inline-label" for="nas-target">マウント先 /mnt/nas/</label>
            <input
              id="nas-target"
              v-model="nasTarget"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="nas-target-input"
            />
            <label class="choice">
              <input v-model="nasReadOnly" type="checkbox" data-testid="nas-read-only" />
              <span>読み取りだけ</span>
            </label>
            <v-btn type="submit" size="small" variant="outlined" data-testid="nas-add">足す</v-btn>
          </form>
          <div v-if="nasError" class="field-error" data-testid="nas-error">{{ nasError }}</div>
        </v-card-text>
      </v-card>

      <!-- 本番環境 -->
      <v-card class="section" variant="outlined">
        <v-card-title>本番環境</v-card-title>
        <v-card-text>
          <div v-if="!environment.production" class="inline-form">
            <span data-testid="production-none">本番環境はありません</span>
            <v-btn size="small" color="primary" data-testid="production-create" @click="onCreateProduction">
              本番環境を作る
            </v-btn>
          </div>
          <div v-else class="inline-form">
            <span data-testid="production-state">{{ productionLabel() }}</span>
            <v-btn size="small" variant="outlined" :to="`/environments/${environment.id}/production`" data-testid="production-link">
              本番環境の詳細
            </v-btn>
          </div>
          <div v-if="productionError" class="field-error" data-testid="production-error">{{ productionError }}</div>
        </v-card-text>
      </v-card>

      <v-dialog v-model="nasDialog" max-width="480">
        <v-card data-testid="nas-dialog">
          <v-card-text>{{ RECREATE_NOTICE }}</v-card-text>
          <v-card-actions>
            <v-spacer />
            <v-btn variant="text" data-testid="nas-cancel" @click="nasDialog = false">やめる</v-btn>
            <v-btn color="primary" variant="flat" data-testid="nas-confirm" @click="runNasAction">作り直す</v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>
    </template>

    <v-btn variant="text" to="/environments">一覧へ戻る</v-btn>
  </div>
</template>

<style scoped>
.port-input {
  width: 100px !important;
}

.app-empty {
  margin-top: 12px;
}

.app-row {
  border-top: 1px solid #ddd;
  margin-top: 14px;
  padding-top: 12px;
}

.app-line {
  margin-top: 8px;
  padding-left: 16px;
}

.app-line .choice {
  margin-bottom: 0;
  align-items: center;
}

.app-line .choice input {
  margin-top: 0;
}

.viewer {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-right: 12px;
}

.share-row {
  margin-bottom: 8px;
}

.share-user {
  min-width: 180px;
}

.nas-add {
  border-top: 1px solid #ddd;
  margin-top: 12px;
  padding-top: 12px;
}

.share-add {
  border-top: 1px solid #ddd;
  margin-top: 12px;
  padding-top: 12px;
}
</style>
