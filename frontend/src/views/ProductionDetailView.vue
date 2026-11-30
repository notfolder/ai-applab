<script setup lang="ts">
// 本番環境の詳細画面。状態、監視、警告、版、操作、本番の .env、上限と起動を待つ時間、公開アプリ、NAS のマウント、中継の記録。
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  addAppViewer,
  addProductionNasMount,
  deleteProduction,
  deleteProductionDotenv,
  getProduction,
  registerProductionApp,
  releaseProduction,
  removeAppViewer,
  removeProductionNasMount,
  restartProduction,
  resumeProduction,
  rollbackProduction,
  setAppVisibility,
  setProductionDotenv,
  setProductionLimits,
  setProductionStartupWait,
  shownError,
  stopProduction,
  unpublishApp,
  type DotenvItem,
  type ProductionDetail,
  type PublishedApp,
  type Visibility,
} from '../api'

/** 操作の実行中のあいだ、詳細を取り直す間隔（ミリ秒）。 */
const RELOAD_INTERVAL = 3000

const STATE_LABELS: Record<string, string> = {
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
const UNCOMMITTED_NOTICE = 'コミットしていない変更は含めていません'
const PROD_DELETE_NOTICE = '本番のデータも消えます。戻せません'
const PROD_RECREATE_NOTICE = '本番環境を作り直します。本番のアプリが止まります'

const route = useRoute()
const environmentId = Number(route.params.id)

const production = ref<ProductionDetail | null>(null)
const pageError = ref('')
const pageNotice = ref('')

let timer: number | undefined
let unmounted = false

function stateLabel(state: string): string {
  return STATE_LABELS[state] ?? state
}

function monitoringLabel(state: string): string {
  return MONITORING_LABELS[state] ?? state
}

/** リモートの既定のブランチの名前。分からなければ基盤が返した文言。 */
function defaultBranchLabel(detail: ProductionDetail): string {
  const branch = detail.default_branch
  if (!branch) {
    return '分かりません'
  }
  return branch.name || branch.message || '分かりません'
}

function shortCommit(commit: string): string {
  return commit.slice(0, 7)
}

function shortTime(text: string): string {
  return text.slice(0, 16)
}

/** 詳細を取り直す。作成中か操作の実行中なら、3 秒後にもう一度取り直す。 */
async function reload(): Promise<void> {
  window.clearTimeout(timer)
  try {
    const detail = await getProduction(environmentId)
    production.value = detail
    limitInputs.memory = String(detail.limits.memory_gb)
    limitInputs.cpus = String(detail.limits.cpus)
    limitInputs.wait = String(detail.startup_wait_minutes)
  } catch (error) {
    pageError.value = shownError(error).message
    return
  }
  if (!unmounted && (production.value.state === 'creating' || production.value.busy)) {
    timer = window.setTimeout(() => void reload(), RELOAD_INTERVAL)
  }
}

/** 操作を頼み、断られたら画面の上に理由を出す。 */
async function operate(action: () => Promise<unknown>): Promise<void> {
  pageError.value = ''
  pageNotice.value = ''
  try {
    await action()
  } catch (error) {
    pageError.value = shownError(error).message
  }
  await reload()
}

// ---- 操作 ----

const releaseCommit = ref('')
const restartService = ref('')

async function onRelease(): Promise<void> {
  pageError.value = ''
  pageNotice.value = ''
  try {
    const result = await releaseProduction(environmentId, releaseCommit.value.trim())
    if (result.uncommitted) {
      pageNotice.value = UNCOMMITTED_NOTICE
    }
    releaseCommit.value = ''
  } catch (error) {
    pageError.value = shownError(error).message
  }
  await reload()
}

function onRestart(): Promise<void> {
  return operate(async () => {
    await restartProduction(environmentId, restartService.value.trim())
    restartService.value = ''
  })
}

const rollbackDialog = ref(false)

function rollbackNotice(): string {
  const previous = production.value?.previous
  return previous ? `前の版（${shortCommit(previous.commit)}）に戻します。データは戻りません` : ''
}

async function confirmRollback(): Promise<void> {
  rollbackDialog.value = false
  await operate(() => rollbackProduction(environmentId))
}

const deleteDialog = ref(false)
const deleteName = ref('')
const deleteError = ref('')

function openDeleteDialog(): void {
  deleteName.value = ''
  deleteError.value = ''
  deleteDialog.value = true
}

async function confirmDelete(): Promise<void> {
  deleteError.value = ''
  try {
    await deleteProduction(environmentId, deleteName.value)
    deleteDialog.value = false
  } catch (error) {
    deleteError.value = shownError(error).message
    return
  }
  await reload()
}

function canRelease(state: string): boolean {
  return state === 'running' || state === 'startup_failed'
}

function canDelete(state: string): boolean {
  return ['running', 'stopped', 'startup_failed', 'error'].includes(state)
}

// ---- 本番の .env ----

const dotenvName = ref('')
const dotenvValue = ref('')
const dotenvSecret = ref(false)
const dotenvError = ref('')
const editing = ref<string | null>(null)
const editValue = ref('')
const editError = ref('')

async function onAddDotenv(): Promise<void> {
  dotenvError.value = ''
  try {
    await setProductionDotenv(environmentId, dotenvName.value.trim(), dotenvValue.value, dotenvSecret.value)
    dotenvName.value = ''
    dotenvValue.value = ''
    dotenvSecret.value = false
  } catch (error) {
    dotenvError.value = shownError(error).message
  }
  await reload()
}

function startEdit(item: DotenvItem): void {
  editing.value = item.name
  editValue.value = item.is_secret ? '' : item.value
  editError.value = ''
}

async function saveEdit(item: DotenvItem): Promise<void> {
  editError.value = ''
  try {
    await setProductionDotenv(environmentId, item.name, editValue.value, item.is_secret)
    editing.value = null
  } catch (error) {
    editError.value = shownError(error).message
  }
  await reload()
}

function onDeleteDotenv(item: DotenvItem): Promise<void> {
  return operate(() => deleteProductionDotenv(environmentId, item.name))
}

// ---- 上限と起動を待つ時間 ----

const limitInputs = reactive({ memory: '', cpus: '', wait: '' })
const limitError = ref('')

async function onChangeLimits(): Promise<void> {
  const current = production.value
  if (!current) {
    return
  }
  limitError.value = ''
  try {
    if (String(current.limits.memory_gb) !== limitInputs.memory || String(current.limits.cpus) !== limitInputs.cpus) {
      await setProductionLimits(environmentId, limitInputs.memory.trim(), limitInputs.cpus.trim())
    }
    if (String(current.startup_wait_minutes) !== limitInputs.wait) {
      await setProductionStartupWait(environmentId, limitInputs.wait.trim())
    }
  } catch (error) {
    limitError.value = shownError(error).message
  }
  await reload()
}

// ---- 公開アプリ（環境の詳細画面と同じ形） ----

const appName = ref('')
const appPort = ref('')
const appFormError = ref('')
const viewerInputs = reactive<Record<number, string>>({})
const viewerErrors = reactive<Record<number, string>>({})

async function onRegisterApp(): Promise<void> {
  appFormError.value = ''
  try {
    await registerProductionApp(environmentId, appName.value.trim(), String(appPort.value).trim())
    appName.value = ''
    appPort.value = ''
  } catch (error) {
    appFormError.value = shownError(error).message
  }
  await reload()
}

function onUnpublish(app: PublishedApp): Promise<void> {
  return operate(() => unpublishApp(app.id))
}

async function onChangeVisibility(app: PublishedApp, visibility: Visibility): Promise<void> {
  viewerErrors[app.id] = ''
  try {
    await setAppVisibility(app.id, visibility)
  } catch (error) {
    viewerErrors[app.id] = shownError(error).message
  }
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

// ---- NAS のマウント（環境の詳細画面と同じ形） ----

const nasPath = ref('')
const nasTarget = ref('')
const nasReadOnly = ref(false)
const nasError = ref('')
const nasDialog = ref(false)
let nasAction: (() => Promise<void>) | null = null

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
    await addProductionNasMount(environmentId, {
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
  confirmRecreate(() => removeProductionNasMount(environmentId, targetPath))
}

onMounted(() => void reload())

onBeforeUnmount(() => {
  unmounted = true
  window.clearTimeout(timer)
})
</script>

<template>
  <div>
    <v-alert v-if="pageError" class="section" color="error" variant="tonal" density="compact" data-testid="prod-error">
      {{ pageError }}
    </v-alert>
    <v-alert v-if="pageNotice" class="section" color="info" variant="tonal" density="compact" data-testid="prod-notice">
      {{ pageNotice }}
    </v-alert>

    <template v-if="production">
      <h2 class="section title-row">
        <span>本番環境 {{ production.environment_name }}（本番）</span>
        <v-btn variant="text" to="/environments" data-testid="prod-back">環境の一覧</v-btn>
      </h2>
      <p class="section">
        状態: <span data-testid="prod-state">{{ stateLabel(production.state) }}</span>
        <span v-if="production.busy" class="muted">（処理中）</span>
        <span class="spacer" />
        監視: <span data-testid="prod-monitoring">{{ monitoringLabel(production.monitoring_state) }}</span>
      </p>
      <v-alert
        v-for="(warning, index) in production.warnings"
        :key="index"
        class="section"
        color="warning"
        variant="tonal"
        density="compact"
        data-testid="prod-warning"
      >
        [警告] {{ warning }}
      </v-alert>
      <div v-if="production.error_message" class="field-error section">{{ production.error_message }}</div>

      <!-- 版 -->
      <v-card class="section" variant="outlined">
        <v-card-title>版</v-card-title>
        <v-card-text>
          <div data-testid="prod-current">
            今の版
            <template v-if="production.current">
              <code>{{ shortCommit(production.current.commit) }}</code> {{ shortTime(production.current.released_at) }}
            </template>
            <template v-else>無し</template>
          </div>
          <div data-testid="prod-previous">
            前の版
            <template v-if="production.previous">
              <code>{{ shortCommit(production.previous.commit) }}</code> {{ shortTime(production.previous.released_at) }}
            </template>
            <template v-else>無し</template>
          </div>
          <div data-testid="prod-last-result">最後の結果: {{ production.last_result || '無し' }}</div>
        </v-card-text>
      </v-card>

      <!-- 操作 -->
      <v-card class="section" variant="outlined">
        <v-card-title>操作</v-card-title>
        <v-card-text>
          <form v-if="canRelease(production.state)" class="inline-form" @submit.prevent="onRelease">
            <label class="inline-label" for="prod-commit">コミット</label>
            <input id="prod-commit" v-model="releaseCommit" class="text-input" type="text" autocomplete="off" data-testid="prod-commit-input" />
            <span class="muted" data-testid="prod-commit-hint">（空ならリモートの既定のブランチの最新）</span>
            <v-btn type="submit" color="primary" data-testid="prod-release">リリース</v-btn>
          </form>
          <div class="muted" data-testid="prod-default-branch">
            リモートの既定のブランチ: {{ defaultBranchLabel(production) }}
          </div>
          <form v-if="canRelease(production.state)" class="inline-form op-line" @submit.prevent="onRestart">
            <label class="inline-label" for="prod-service">サービス</label>
            <input id="prod-service" v-model="restartService" class="text-input" type="text" autocomplete="off" data-testid="prod-service-input" />
            <span class="muted">（空ならすべて）</span>
            <v-btn type="submit" variant="outlined" data-testid="prod-restart">再起動</v-btn>
          </form>
          <div class="inline-form op-line">
            <v-btn
              v-if="production.state === 'running' && production.previous"
              variant="outlined"
              data-testid="prod-rollback"
              @click="rollbackDialog = true"
            >
              前の版に戻す
            </v-btn>
            <v-btn v-if="canRelease(production.state)" variant="outlined" data-testid="prod-stop" @click="operate(() => stopProduction(environmentId))">
              停止
            </v-btn>
            <v-btn v-if="production.state === 'stopped'" variant="outlined" data-testid="prod-resume" @click="operate(() => resumeProduction(environmentId))">
              再開
            </v-btn>
            <v-btn v-if="canDelete(production.state)" variant="outlined" color="error" data-testid="prod-delete" @click="openDeleteDialog">
              削除
            </v-btn>
          </div>
        </v-card-text>
      </v-card>

      <!-- 本番の .env -->
      <v-card class="section" variant="outlined">
        <v-card-title>本番の .env</v-card-title>
        <v-card-text>
          <div v-if="production.dotenv.length === 0" class="muted">項目はありません</div>
          <div v-for="item in production.dotenv" :key="item.name" class="dotenv-row" :data-testid="`dotenv-row-${item.name}`">
            <div class="inline-form">
              <code class="dotenv-name">{{ item.name }}</code>
              <span data-testid="dotenv-value">{{ item.value }}<span v-if="item.is_secret">（秘密）</span></span>
              <v-btn size="small" variant="outlined" data-testid="dotenv-edit" @click="startEdit(item)">変える</v-btn>
              <v-btn size="small" variant="outlined" color="error" data-testid="dotenv-delete" @click="onDeleteDotenv(item)">消す</v-btn>
            </div>
            <form v-if="editing === item.name" class="inline-form op-line" @submit.prevent="saveEdit(item)">
              <input
                v-model="editValue"
                class="text-input"
                :type="item.is_secret ? 'password' : 'text'"
                autocomplete="off"
                data-testid="dotenv-edit-input"
              />
              <v-btn type="submit" size="small" variant="outlined" data-testid="dotenv-edit-save">変える</v-btn>
              <v-btn size="small" variant="text" @click="editing = null">やめる</v-btn>
            </form>
            <div v-if="editing === item.name && editError" class="field-error" data-testid="dotenv-edit-error">{{ editError }}</div>
          </div>
          <form class="inline-form dotenv-add" @submit.prevent="onAddDotenv">
            <label class="inline-label" for="dotenv-name">名前</label>
            <input id="dotenv-name" v-model="dotenvName" class="text-input" type="text" autocomplete="off" data-testid="dotenv-name-input" />
            <label class="inline-label" for="dotenv-value">値</label>
            <input
              id="dotenv-value"
              v-model="dotenvValue"
              class="text-input"
              :type="dotenvSecret ? 'password' : 'text'"
              autocomplete="off"
              data-testid="dotenv-value-input"
            />
            <label class="choice">
              <input v-model="dotenvSecret" type="checkbox" data-testid="dotenv-secret" />
              <span>秘密（値を伏せ字で入れる）</span>
            </label>
            <v-btn type="submit" size="small" variant="outlined" data-testid="dotenv-add">足す</v-btn>
          </form>
          <div v-if="dotenvError" class="field-error" data-testid="dotenv-error">{{ dotenvError }}</div>
        </v-card-text>
      </v-card>

      <!-- 上限と起動を待つ時間 -->
      <v-card class="section" variant="outlined">
        <v-card-title>上限と起動を待つ時間</v-card-title>
        <v-card-text>
          <form class="inline-form" @submit.prevent="onChangeLimits">
            <label class="inline-label" for="limit-memory">メモリ</label>
            <input id="limit-memory" v-model="limitInputs.memory" class="text-input small-input" type="text" inputmode="numeric" data-testid="limit-memory" />
            <span>GB（最大 {{ production.limits.memory_max }}）</span>
            <label class="inline-label" for="limit-cpus">CPU</label>
            <input id="limit-cpus" v-model="limitInputs.cpus" class="text-input small-input" type="text" inputmode="numeric" data-testid="limit-cpus" />
            <span>個（最大 {{ production.limits.cpus_max }}）</span>
            <label class="inline-label" for="limit-wait">起動を待つ時間</label>
            <input id="limit-wait" v-model="limitInputs.wait" class="text-input small-input" type="text" inputmode="numeric" data-testid="limit-wait" />
            <span>分</span>
            <v-btn type="submit" size="small" variant="outlined" data-testid="limit-save">変える</v-btn>
          </form>
          <div v-if="limitError" class="field-error" data-testid="limit-error">{{ limitError }}</div>
        </v-card-text>
      </v-card>

      <!-- 公開アプリ -->
      <v-card class="section" variant="outlined">
        <v-card-title>公開アプリ</v-card-title>
        <v-card-text>
          <form class="inline-form" @submit.prevent="onRegisterApp">
            <label class="inline-label" for="prod-app-name">名前</label>
            <input id="prod-app-name" v-model="appName" class="text-input" type="text" autocomplete="off" data-testid="app-name-input" />
            <label class="inline-label" for="prod-app-port">ポート番号</label>
            <input id="prod-app-port" v-model="appPort" class="text-input small-input" type="text" inputmode="numeric" autocomplete="off" data-testid="app-port-input" />
            <v-btn type="submit" color="primary" data-testid="app-register">登録</v-btn>
            <span class="muted">（{{ production.max_apps }} 個まで）</span>
          </form>
          <div v-if="appFormError" class="field-error" data-testid="app-form-error">{{ appFormError }}</div>
          <div v-if="production.apps.length === 0" class="muted app-empty">公開アプリはありません</div>
          <div v-for="app in production.apps" :key="app.id" class="app-row" :data-testid="`app-row-${app.name}`">
            <div class="inline-form">
              <strong>{{ app.name }}</strong>
              <span>{{ app.internal_port }}</span>
              <a :href="app.url" target="_blank" rel="noopener" data-testid="app-url">{{ app.url }}</a>
              <v-btn size="small" variant="outlined" color="error" data-testid="app-unpublish" @click="onUnpublish(app)">取り下げ</v-btn>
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
                <v-btn v-else size="x-small" variant="outlined" :data-testid="`app-viewer-remove-${viewer.username}`" @click="onRemoveViewer(app, viewer.username)">
                  外す
                </v-btn>
              </span>
            </div>
            <form class="inline-form app-line" @submit.prevent="onAddViewer(app)">
              <label class="inline-label" :for="`prod-app-viewer-input-${app.id}`">ユーザー名</label>
              <input
                :id="`prod-app-viewer-input-${app.id}`"
                v-model="viewerInputs[app.id]"
                class="text-input"
                type="text"
                autocomplete="off"
                data-testid="app-viewer-input"
              />
              <v-btn type="submit" size="small" variant="outlined" data-testid="app-viewer-add">足す</v-btn>
            </form>
            <div v-if="viewerErrors[app.id]" class="field-error" data-testid="app-viewer-error">{{ viewerErrors[app.id] }}</div>
          </div>
        </v-card-text>
      </v-card>

      <!-- NAS のマウント -->
      <v-card class="section" variant="outlined">
        <v-card-title>NAS のマウント</v-card-title>
        <v-card-text>
          <div v-if="production.nas_mounts.length === 0" class="muted">マウントはありません</div>
          <div v-for="mount in production.nas_mounts" :key="mount.target_path" class="inline-form" data-testid="nas-row">
            <code>{{ mount.nas_path }}</code>
            <span>-&gt;</span>
            <code>{{ mount.target_path }}</code>
            <span>{{ mount.read_only ? '読み取りだけ' : '読み書き' }}</span>
            <v-btn size="small" variant="outlined" data-testid="nas-remove" @click="onRemoveNasMount(mount.target_path)">外す</v-btn>
          </div>
          <form class="inline-form nas-add" @submit.prevent="onAddNasMount">
            <label class="inline-label" for="prod-nas-path">NAS 側のフォルダ</label>
            <input id="prod-nas-path" v-model="nasPath" class="text-input" type="text" autocomplete="off" data-testid="nas-path-input" />
            <label class="inline-label" for="prod-nas-target">マウント先 /mnt/nas/</label>
            <input id="prod-nas-target" v-model="nasTarget" class="text-input" type="text" autocomplete="off" data-testid="nas-target-input" />
            <label class="choice">
              <input v-model="nasReadOnly" type="checkbox" data-testid="nas-read-only" />
              <span>読み取りだけ</span>
            </label>
            <v-btn type="submit" size="small" variant="outlined" data-testid="nas-add">足す</v-btn>
          </form>
          <div v-if="nasError" class="field-error" data-testid="nas-error">{{ nasError }}</div>
        </v-card-text>
      </v-card>

      <!-- 中継の記録 -->
      <v-card class="section" variant="outlined">
        <v-card-title>中継の記録（直近 90 日、新しい順）</v-card-title>
        <v-card-text>
          <div v-if="production.relay_records.length === 0" class="muted">記録はありません</div>
          <div v-for="(record, index) in production.relay_records" :key="index" class="inline-form" data-testid="relay-row">
            <span>{{ shortTime(record.recorded_at) }}</span>
            <strong>{{ record.operation }}</strong>
            <code v-if="record.command">{{ record.command }}</code>
            <span v-if="record.refused" class="field-error">断った</span>
          </div>
        </v-card-text>
      </v-card>

      <v-dialog v-model="rollbackDialog" max-width="520">
        <v-card data-testid="rollback-dialog">
          <v-card-text>{{ rollbackNotice() }}</v-card-text>
          <v-card-actions>
            <v-spacer />
            <v-btn variant="text" data-testid="rollback-cancel" @click="rollbackDialog = false">やめる</v-btn>
            <v-btn color="primary" variant="flat" data-testid="rollback-confirm" @click="confirmRollback">戻す</v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>

      <v-dialog v-model="deleteDialog" max-width="520">
        <v-card data-testid="prod-delete-dialog">
          <v-card-text>
            <div class="section">{{ PROD_DELETE_NOTICE }}</div>
            <div class="form-field">
              <label for="prod-delete-name">確かめるため、環境の名前を入力してください</label>
              <input
                id="prod-delete-name"
                v-model="deleteName"
                class="text-input"
                type="text"
                autocomplete="off"
                data-testid="prod-delete-name-input"
                @keydown.enter.prevent="confirmDelete"
              />
              <div v-if="deleteError" class="field-error" data-testid="prod-delete-error">{{ deleteError }}</div>
            </div>
          </v-card-text>
          <v-card-actions>
            <v-spacer />
            <v-btn variant="text" data-testid="prod-delete-cancel" @click="deleteDialog = false">やめる</v-btn>
            <v-btn color="error" variant="flat" data-testid="prod-delete-confirm" @click="confirmDelete">削除</v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>

      <v-dialog v-model="nasDialog" max-width="480">
        <v-card data-testid="nas-dialog">
          <v-card-text>{{ PROD_RECREATE_NOTICE }}</v-card-text>
          <v-card-actions>
            <v-spacer />
            <v-btn variant="text" data-testid="nas-cancel" @click="nasDialog = false">やめる</v-btn>
            <v-btn color="primary" variant="flat" data-testid="nas-confirm" @click="runNasAction">作り直す</v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>
    </template>
  </div>
</template>

<style scoped>
.title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.spacer {
  display: inline-block;
  width: 24px;
}

.op-line {
  margin-top: 10px;
}

.small-input {
  width: 80px !important;
}

.dotenv-row {
  border-top: 1px solid #ddd;
  padding: 8px 0;
}

.dotenv-name {
  min-width: 200px;
}

.dotenv-add,
.nas-add {
  border-top: 1px solid #ddd;
  margin-top: 12px;
  padding-top: 12px;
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
</style>
