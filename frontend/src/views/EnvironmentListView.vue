<script setup lang="ts">
// 環境の一覧画面。基盤からの連絡、環境の一覧（本番環境の状態を含む）、環境ごとの開く・詳細・本番・停止・再開・削除。
import { onBeforeUnmount, onMounted, ref } from 'vue'

import {
  deleteEnvironment,
  getUnsavedChanges,
  listAnnouncements,
  listEnvironments,
  resumeEnvironment,
  shownError,
  stopEnvironment,
  type EnvironmentSummary,
  type UnsavedStatus,
} from '../api'

/** 作成中か操作の実行中の環境があるあいだ、一覧を取り直す間隔（ミリ秒）。 */
const RELOAD_INTERVAL = 3000

const STATE_LABELS: Record<string, string> = {
  creating: '作成中',
  running: '稼働中',
  stopped: '停止中',
  error: 'エラー',
}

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

/** セットの列の表示。基盤が返したセットの名前の一覧を「, 」で並べる。一覧が空なら「-」。 */
function setNamesLabel(setNames: string[] | undefined): string {
  return setNames && setNames.length > 0 ? setNames.join(', ') : '-'
}

/** 本番の列の表示。本番環境が無ければ「無し」、あれば「本番環境の状態・監視の状態」。 */
function productionLabel(environment: EnvironmentSummary): string {
  const production = environment.production
  if (!production) {
    return '無し'
  }
  const state = PRODUCTION_STATE_LABELS[production.state] ?? production.state
  const monitoring = MONITORING_LABELS[production.monitoring_state] ?? production.monitoring_state
  return `${state}・${monitoring}`
}

/** 一覧を取り直し続けるか。作成中か操作の実行中の環境か、本番環境があるあいだは取り直す。 */
function needsReload(environment: EnvironmentSummary): boolean {
  return environment.state === 'creating' || environment.busy || environment.production !== null
}

const announcements = ref<string[]>([])
const environments = ref<EnvironmentSummary[]>([])
const loaded = ref(false)
const listError = ref('')

let timer: number | undefined
let unmounted = false

function stateLabel(state: string): string {
  return STATE_LABELS[state] ?? state
}

function canDelete(state: string): boolean {
  return state === 'running' || state === 'stopped' || state === 'error'
}

/** 一覧を取り直す。作成中か操作の実行中の環境があれば、3 秒後にもう一度取り直す。 */
async function reload(): Promise<void> {
  window.clearTimeout(timer)
  try {
    environments.value = await listEnvironments()
    loaded.value = true
  } catch (error) {
    listError.value = shownError(error).message
    // 取り直しが一度失敗しても、処理中の環境を見失わないよう、もう一度試す
    if (!unmounted && loaded.value) {
      timer = window.setTimeout(() => void reload(), RELOAD_INTERVAL)
    }
    return
  }
  if (!unmounted && environments.value.some(needsReload)) {
    timer = window.setTimeout(() => void reload(), RELOAD_INTERVAL)
  }
}

async function loadAnnouncements(): Promise<void> {
  try {
    announcements.value = await listAnnouncements()
  } catch {
    // 連絡を取得できなくても、環境の一覧は使えるようにする
    announcements.value = []
  }
}

/** 停止と再開。断られたら（ほかの操作を実行中など）、一覧の上に理由を出す。 */
async function operate(action: (environmentId: number) => Promise<unknown>, environment: EnvironmentSummary): Promise<void> {
  listError.value = ''
  try {
    await action(environment.id)
  } catch (error) {
    listError.value = shownError(error).message
  }
  await reload()
}

// ---- 削除の確認 ----

const deleteDialog = ref(false)
const deleteTarget = ref<EnvironmentSummary | null>(null)
const deleteUnsaved = ref<UnsavedStatus | null>(null)
const deleteName = ref('')
const deleteError = ref('')
const deleting = ref(false)

const UNSAVED_NOTICES: Record<UnsavedStatus, string> = {
  unsaved: 'Git に保管していない変更があります。削除すると戻せません',
  unknown: 'Git に保管していない変更があるかを確認できません',
  clean: '',
}

function unsavedNotice(): string {
  return deleteUnsaved.value ? UNSAVED_NOTICES[deleteUnsaved.value] ?? '' : ''
}

/** 削除の確認を開き、Git に保管していない変更があるかを基盤に確かめる。 */
async function openDeleteDialog(environment: EnvironmentSummary): Promise<void> {
  deleteTarget.value = environment
  deleteUnsaved.value = null
  deleteName.value = ''
  deleteError.value = ''
  deleteDialog.value = true
  try {
    const status = await getUnsavedChanges(environment.id)
    // 確かめているあいだに、別の環境の確認に切り替わっていたら捨てる
    if (deleteTarget.value?.id === environment.id) {
      deleteUnsaved.value = status
    }
  } catch (error) {
    if (deleteTarget.value?.id === environment.id) {
      deleteError.value = shownError(error).message
    }
  }
}

function closeDeleteDialog(): void {
  deleteDialog.value = false
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value
  if (!target || deleting.value) {
    return
  }
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteEnvironment(target.id, deleteName.value)
    deleteDialog.value = false
    await reload()
  } catch (error) {
    deleteError.value = shownError(error).message
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  void loadAnnouncements()
  void reload()
})

onBeforeUnmount(() => {
  unmounted = true
  window.clearTimeout(timer)
})
</script>

<template>
  <div>
    <v-card v-if="announcements.length > 0" class="section" variant="tonal" color="info">
      <v-card-text>
        <div v-for="(announcement, index) in announcements" :key="index" data-testid="announcement">
          [連絡] {{ announcement }}
        </div>
      </v-card-text>
    </v-card>

    <v-alert v-if="listError" class="section" color="error" variant="tonal" density="compact" data-testid="list-error">
      {{ listError }}
    </v-alert>

    <v-card class="section" variant="outlined">
      <v-card-title class="list-title">
        <span>環境</span>
        <v-btn color="primary" to="/environments/new" data-testid="env-create-link">環境を作る</v-btn>
      </v-card-title>
      <v-card-text>
        <v-table v-if="environments.length > 0">
          <thead>
            <tr>
              <th>名前</th>
              <th>セット</th>
              <th>状態</th>
              <th>公開アプリ</th>
              <th>本番</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="environment in environments" :key="environment.id" :data-testid="`env-row-${environment.name}`">
              <td>
                <div class="env-name">{{ environment.name }}</div>
                <div v-if="environment.has_set_update" class="notice" data-testid="env-update-notice">
                  セットに新しい版があります。使うには環境を作り直してください
                </div>
                <div v-if="environment.error_message" class="field-error" data-testid="env-error">
                  {{ environment.error_message }}
                </div>
              </td>
              <td data-testid="env-set">{{ setNamesLabel(environment.set_names) }}</td>
              <td>
                <span data-testid="env-state">{{ stateLabel(environment.state) }}</span>
                <span v-if="environment.busy && environment.state !== 'creating'" class="muted">（処理中）</span>
              </td>
              <td data-testid="env-app-count">{{ environment.app_count }}</td>
              <td data-testid="env-production">{{ productionLabel(environment) }}</td>
              <td>
                <div class="actions">
                  <v-btn
                    v-if="environment.state === 'running'"
                    size="small"
                    color="primary"
                    variant="tonal"
                    :href="environment.screen_url"
                    target="_blank"
                    rel="noopener"
                    data-testid="env-open"
                  >
                    開く
                  </v-btn>
                  <v-btn size="small" variant="outlined" :to="`/environments/${environment.id}`" data-testid="env-detail">
                    詳細
                  </v-btn>
                  <v-btn
                    v-if="environment.production"
                    size="small"
                    variant="outlined"
                    :to="`/environments/${environment.id}/production`"
                    data-testid="env-production-link"
                  >
                    本番
                  </v-btn>
                  <v-btn
                    v-if="environment.state === 'running'"
                    size="small"
                    variant="outlined"
                    data-testid="env-stop"
                    @click="operate(stopEnvironment, environment)"
                  >
                    停止
                  </v-btn>
                  <v-btn
                    v-if="environment.state === 'stopped'"
                    size="small"
                    variant="outlined"
                    data-testid="env-resume"
                    @click="operate(resumeEnvironment, environment)"
                  >
                    再開
                  </v-btn>
                  <v-btn
                    v-if="canDelete(environment.state)"
                    size="small"
                    variant="outlined"
                    color="error"
                    data-testid="env-delete"
                    @click="openDeleteDialog(environment)"
                  >
                    削除
                  </v-btn>
                </div>
              </td>
            </tr>
          </tbody>
        </v-table>
        <div v-else-if="loaded" class="muted">環境はまだありません。「環境を作る」から作成してください</div>
      </v-card-text>
    </v-card>

    <v-dialog v-model="deleteDialog" max-width="520">
      <v-card data-testid="delete-dialog">
        <v-card-title>環境「{{ deleteTarget?.name }}」を削除します</v-card-title>
        <v-card-text>
          <v-alert
            v-if="unsavedNotice()"
            class="mb-4"
            color="warning"
            variant="tonal"
            density="compact"
            data-testid="delete-unsaved-notice"
          >
            {{ unsavedNotice() }}
          </v-alert>
          <div class="form-field">
            <label for="delete-name">確認のため、環境の名前を入力してください</label>
            <input
              id="delete-name"
              v-model="deleteName"
              class="text-input"
              type="text"
              autocomplete="off"
              data-testid="delete-name-input"
              @keydown.enter.prevent="confirmDelete"
            />
            <div v-if="deleteError" class="field-error" data-testid="delete-error">{{ deleteError }}</div>
          </div>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" data-testid="delete-cancel" @click="closeDeleteDialog">やめる</v-btn>
          <v-btn color="error" variant="flat" :disabled="deleting" data-testid="delete-confirm" @click="confirmDelete">
            削除する
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<style scoped>
.list-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.env-name {
  font-weight: 500;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 0;
}
</style>
