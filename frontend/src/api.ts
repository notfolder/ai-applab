// 基盤の API の呼び出しと、エラーの形の読み取り。画面のファイルは、通信をすべてこのファイルの関数で行う。
import { reactive } from 'vue'

// ---- 応答の形 ----

/** ログインしている自分の情報。 */
export interface Me {
  id: number
  username: string
  display_name: string
  role: 'admin' | 'user' | string
}

/** 利用者の管理画面の 1 行。 */
export interface User extends Me {
  is_active: boolean
  has_production?: boolean
}

/** 利用者の管理画面の、利用者の環境の 1 行。 */
export interface UserEnvironment {
  id: number
  name: string
  has_production: boolean
}

/** 環境の状態。 */
export type EnvironmentState = 'creating' | 'running' | 'stopped' | 'error'

/** 環境の一覧の 1 行。 */
export interface EnvironmentSummary {
  id: number
  owner: string
  name: string
  /** 環境に入れたセットの名前（表示の順）。セットを選ばない環境は空 */
  set_names: string[]
  state: EnvironmentState | string
  error_message: string | null
  busy: boolean
  app_count: number
  screen_port: number
  screen_url: string
  has_set_update?: boolean
  production: ProductionSummary | null
}

/** 本番環境の状態。 */
export type ProductionState =
  | 'creating'
  | 'running'
  | 'releasing'
  | 'rolling_back'
  | 'changing'
  | 'stopped'
  | 'startup_failed'
  | 'error'

/** 本番環境の要約（環境の一覧と詳細に付く）。 */
export interface ProductionSummary {
  id: number
  state: ProductionState | string
  monitoring_state: 'unmonitored' | 'up' | 'down' | string
  busy: boolean
}

/** 公開アプリを開ける人。 */
export interface Viewer {
  username: string
  display_name: string
  is_owner: boolean
}

/** 開ける人の範囲。 */
export type Visibility = 'specified' | 'all'

/** 公開アプリ。 */
export interface PublishedApp {
  id: number
  environment_id: number | null
  production_id?: number | null
  name: string
  internal_port: number
  public_port: number
  url: string
  visibility: Visibility | string
  viewers: Viewer[]
}

/** SMB 共有の権限。 */
export type Permission = 'read' | 'write'

/** SMB 共有の権限の 1 行。 */
export interface SharePermission {
  username: string
  display_name: string
  permission: Permission | string
  is_owner: boolean
}

/** NAS のマウントの 1 件。 */
export interface NasMount {
  nas_path: string
  target_path: string
  read_only: boolean
}

/** 環境の詳細。 */
export interface EnvironmentDetail extends EnvironmentSummary {
  warnings: string[]
  apps: PublishedApp[]
  share: { name: string; path: string; permissions: SharePermission[] }
  nas_mounts: NasMount[]
  max_apps: number
}

/** リリースした版。 */
export interface ReleasedVersion {
  commit: string
  released_at: string
}

/** 本番の .env の項目。秘密は末尾 4 文字だけの伏せ字。 */
export interface DotenvItem {
  name: string
  value: string
  is_secret: boolean
}

/** 中継の記録の 1 件。 */
export interface RelayRecord {
  recorded_at: string
  operation: string
  command: string
  refused: boolean
}

/** 本番環境の詳細。 */
export interface ProductionDetail {
  id: number
  environment_id: number
  environment_name: string
  state: ProductionState | string
  monitoring_state: string
  busy: boolean
  error_message: string | null
  warnings: string[]
  current: ReleasedVersion | null
  previous: ReleasedVersion | null
  last_result: string | null
  apps: PublishedApp[]
  max_apps: number
  limits: { memory_gb: number; cpus: number; memory_max: number; cpus_max: number }
  startup_wait_minutes: number
  nas_mounts: NasMount[]
  dotenv: DotenvItem[]
  relay_records: RelayRecord[]
  /** リモートの既定のブランチの名前。分からなければ name が null で、message に理由の文言 */
  default_branch: { name: string | null; message?: string }
}

/** 作成画面に出すセット。 */
export interface SkillSet {
  name: string
  description: string
  /** グループの名前。無ければ空 */
  group: string
}

/** セットの一覧と、作れる環境の残りの数。 */
export interface SkillSetList {
  skill_sets: SkillSet[]
  remaining: number
  max: number
}

/** 登録済みの接続設定。キーとトークンは伏せ字。 */
export interface ConnectionSettings {
  ai_mode: string
  ai_base_url: string
  ai_key_masked: string
  ai_model: string
  git_kind: string
  git_host: string
  git_token_masked: string
  git_user_name: string
  git_user_email: string
}

/** 接続設定の保存で送る内容。キーとトークンは、空なら登録済みの値を変えない。 */
export interface ConnectionSettingsInput {
  ai_mode: string
  ai_base_url: string
  ai_key: string
  ai_model: string
  git_kind: string
  git_host: string
  git_token: string
  git_user_name: string
  git_user_email: string
  /** 真なら登録済みのアクセストークンを消す。 */
  clear_git_token?: boolean
}

/** Git に保管していない変更があるかの確認の結果。 */
export type UnsavedStatus = 'unsaved' | 'clean' | 'unknown'

// ---- エラー ----

/** API が返したエラー。`field` があれば入力欄の下に、無ければ画面の上に `message` を出す。 */
export interface ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly field: string | null
}

/** API のエラーを作る。 */
function makeApiError(status: number, code: string, message: string, field: string | null): ApiError {
  const error = new Error(message)
  error.name = 'ApiError'
  return Object.assign(error, { status, code, field })
}

/** 捕まえた例外が API のエラーかどうか。 */
function isApiError(error: unknown): error is ApiError {
  return error instanceof Error && error.name === 'ApiError'
}

/** 捕まえた例外を、画面に出せるエラーの形にそろえる。 */
export function toApiError(error: unknown): ApiError {
  if (isApiError(error)) {
    return error
  }
  return makeApiError(0, 'error', 'エラーが発生しました', null)
}

/** 画面に出すエラー（文言と、結びつく入力欄の名前）。 */
export interface ShownError {
  message: string
  field: string | null
}

/** 捕まえた例外を、画面に出すエラーにする。 */
export function shownError(error: unknown): ShownError {
  const apiError = toApiError(error)
  return { message: apiError.message, field: apiError.field }
}

// ---- ログインの状態 ----

/** ログインしている利用者。ログインしていなければ `user` は null。 */
export const session = reactive<{ user: Me | null }>({ user: null })

let unauthorizedHandler: (() => void) | null = null

/** ログインが切れていたとき（API が 401 を返したとき）に呼ぶ処理を登録する。 */
export function setUnauthorizedHandler(handler: () => void): void {
  unauthorizedHandler = handler
}

// ---- 通信 ----

interface RequestOptions {
  /** 401 のときに、ログイン画面へ移す処理を呼ばない。 */
  skipUnauthorizedHandler?: boolean
}

async function request<T>(method: string, path: string, body?: unknown, options: RequestOptions = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw makeApiError(0, 'network', '基盤に接続できません', null)
  }

  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (response.ok) {
    return payload as T
  }

  const data = (payload && typeof payload === 'object' ? payload : {}) as Record<string, unknown>
  const error = makeApiError(
    response.status,
    typeof data.code === 'string' ? data.code : 'error',
    typeof data.message === 'string' && data.message ? data.message : 'エラーが発生しました',
    typeof data.field === 'string' && data.field ? data.field : null,
  )
  if (response.status === 401 && !options.skipUnauthorizedHandler) {
    session.user = null
    unauthorizedHandler?.()
  }
  throw error
}

function segment(value: string | number): string {
  return encodeURIComponent(String(value))
}

// ---- 認証 ----

/** ユーザー名とパスワードでログインする。 */
export async function login(username: string, password: string): Promise<void> {
  await request('POST', '/api/auth/login', { username, password }, { skipUnauthorizedHandler: true })
}

/** ログアウトする。 */
export async function logout(): Promise<void> {
  await request('POST', '/api/auth/logout', {}, { skipUnauthorizedHandler: true })
  session.user = null
}

/** 自分の情報を取り直して、ログインの状態に入れる。ログインしていなければ null。 */
export async function loadSession(): Promise<Me | null> {
  try {
    session.user = await request<Me>('GET', '/api/auth/me', undefined, { skipUnauthorizedHandler: true })
  } catch (error) {
    session.user = null
    if (toApiError(error).status !== 401) {
      throw error
    }
  }
  return session.user
}

/** 自分のパスワードを変える。 */
export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await request('PUT', '/api/auth/password', { current_password: currentPassword, new_password: newPassword })
}

// ---- 利用者の管理 ----

/** 利用者の一覧を取得する。 */
export function listUsers(): Promise<User[]> {
  return request<User[]>('GET', '/api/users')
}

/** 利用者を登録する。 */
export function registerUser(input: {
  username: string
  display_name: string
  password: string
  is_admin: boolean
}): Promise<User> {
  return request<User>('POST', '/api/users', input)
}

/** 利用者を無効にする。 */
export function disableUser(userId: number): Promise<User> {
  return request<User>('POST', `/api/users/${segment(userId)}/disable`, {})
}

/** 利用者を有効にする。 */
export function enableUser(userId: number): Promise<User> {
  return request<User>('POST', `/api/users/${segment(userId)}/enable`, {})
}

/** 利用者の環境の一覧（名前、本番環境の有無）を取得する。 */
export function listUserEnvironments(userId: number): Promise<UserEnvironment[]> {
  return request<UserEnvironment[]>('GET', `/api/users/${segment(userId)}/environments`)
}

/** 利用者の環境の持ち主を、新しい持ち主のユーザー名の利用者に変える。 */
export function transferEnvironmentOwner(
  userId: number,
  environmentId: number,
  username: string,
): Promise<EnvironmentSummary> {
  return request<EnvironmentSummary>(
    'POST',
    `/api/users/${segment(userId)}/environments/${segment(environmentId)}/transfer`,
    { username },
  )
}

/** 利用者のパスワードを再設定する。 */
export function resetUserPassword(userId: number, password: string): Promise<User> {
  return request<User>('POST', `/api/users/${segment(userId)}/reset-password`, { password })
}

// ---- 接続設定 ----

/** 本人の接続設定を取得する。 */
export function getConnectionSettings(): Promise<ConnectionSettings> {
  return request<ConnectionSettings>('GET', '/api/connection-settings')
}

/** 本人の接続設定を保存する。 */
export function saveConnectionSettings(input: ConnectionSettingsInput): Promise<ConnectionSettings> {
  return request<ConnectionSettings>('PUT', '/api/connection-settings', input)
}

// ---- 環境 ----

/** 基盤からの連絡の一覧を取得する。 */
export async function listAnnouncements(): Promise<string[]> {
  const result = await request<{ announcements: string[] }>('GET', '/api/announcements')
  return result.announcements ?? []
}

/** セットの一覧と、作れる環境の残りの数を取得する。 */
export function listSkillSets(): Promise<SkillSetList> {
  return request<SkillSetList>('GET', '/api/skill-sets')
}

/** 自分の環境の一覧を取得する。 */
export function listEnvironments(): Promise<EnvironmentSummary[]> {
  return request<EnvironmentSummary[]>('GET', '/api/environments')
}

/** 環境の作成を頼む。`setNames` は選んだセットの名前（一覧の順）。セットを選ばないときは空にする。 */
export function createEnvironment(
  name: string,
  setNames: string[],
  repositoryUrl = '',
): Promise<EnvironmentSummary> {
  return request<EnvironmentSummary>('POST', '/api/environments', {
    name,
    set_names: setNames,
    repository_url: repositoryUrl,
  })
}

/** 環境の詳細を取得する。 */
export function getEnvironment(environmentId: number | string): Promise<EnvironmentDetail> {
  return request<EnvironmentDetail>('GET', `/api/environments/${segment(environmentId)}`)
}

/** 環境を停止する。 */
export function stopEnvironment(environmentId: number): Promise<EnvironmentSummary> {
  return request<EnvironmentSummary>('POST', `/api/environments/${segment(environmentId)}/stop`, {})
}

/** 環境を再開する。 */
export function resumeEnvironment(environmentId: number): Promise<EnvironmentSummary> {
  return request<EnvironmentSummary>('POST', `/api/environments/${segment(environmentId)}/resume`, {})
}

/** 削除の前に、Git に保管していない変更があるかを確かめる。 */
export async function getUnsavedChanges(environmentId: number): Promise<UnsavedStatus> {
  const result = await request<{ status: UnsavedStatus }>(
    'GET',
    `/api/environments/${segment(environmentId)}/unsaved-changes`,
  )
  return result.status
}

/** 確認のために入力された名前を付けて、環境を削除する。 */
export async function deleteEnvironment(environmentId: number, name: string): Promise<void> {
  await request('DELETE', `/api/environments/${segment(environmentId)}`, { name })
}

// ---- 公開アプリ ----

/** 公開アプリを登録する。 */
export function registerApp(environmentId: number, name: string, port: string): Promise<PublishedApp> {
  return request<PublishedApp>('POST', `/api/environments/${segment(environmentId)}/apps`, { name, port })
}

/** 公開を取り下げる。 */
export async function unpublishApp(appId: number): Promise<void> {
  await request('DELETE', `/api/apps/${segment(appId)}`)
}

/** 開ける人の範囲を切り替える。 */
export function setAppVisibility(appId: number, visibility: Visibility): Promise<PublishedApp> {
  return request<PublishedApp>('PUT', `/api/apps/${segment(appId)}/visibility`, { visibility })
}

/** 開ける人を足す。 */
export function addAppViewer(appId: number, username: string): Promise<PublishedApp> {
  return request<PublishedApp>('POST', `/api/apps/${segment(appId)}/viewers`, { username })
}

/** 開ける人を外す。 */
export function removeAppViewer(appId: number, username: string): Promise<PublishedApp> {
  return request<PublishedApp>('DELETE', `/api/apps/${segment(appId)}/viewers/${segment(username)}`)
}

// ---- SMB 共有の権限 ----

/** 利用者の SMB 共有の権限を足すか変える。 */
export async function setSharePermission(
  environmentId: number,
  username: string,
  permission: string,
): Promise<SharePermission[]> {
  const result = await request<{ permissions: SharePermission[] }>(
    'PUT',
    `/api/environments/${segment(environmentId)}/share-permissions/${segment(username)}`,
    { permission },
  )
  return result.permissions
}

/** 利用者の SMB 共有の権限を消す。 */
export async function removeSharePermission(environmentId: number, username: string): Promise<SharePermission[]> {
  const result = await request<{ permissions: SharePermission[] }>(
    'DELETE',
    `/api/environments/${segment(environmentId)}/share-permissions/${segment(username)}`,
  )
  return result.permissions
}

// ---- NAS のマウント ----

/** NAS のマウントの追加で送る内容。 */
export interface NasMountInput {
  nas_path: string
  target_path: string
  read_only: boolean
}

/** 環境の NAS のマウントの追加を頼む（環境を作り直す）。 */
export async function addEnvironmentNasMount(environmentId: number, input: NasMountInput): Promise<void> {
  await request('POST', `/api/environments/${segment(environmentId)}/nas-mounts`, input)
}

/** 環境の NAS のマウントの解除を頼む（環境を作り直す）。 */
export async function removeEnvironmentNasMount(environmentId: number, targetPath: string): Promise<void> {
  await request(
    'DELETE',
    `/api/environments/${segment(environmentId)}/nas-mounts?target_path=${encodeURIComponent(targetPath)}`,
  )
}

/** 本番環境の NAS のマウントの追加を頼む（本番環境を作り直す）。 */
export async function addProductionNasMount(environmentId: number, input: NasMountInput): Promise<void> {
  await request('POST', `/api/environments/${segment(environmentId)}/production/nas-mounts`, input)
}

/** 本番環境の NAS のマウントの解除を頼む（本番環境を作り直す）。 */
export async function removeProductionNasMount(environmentId: number, targetPath: string): Promise<void> {
  await request(
    'DELETE',
    `/api/environments/${segment(environmentId)}/production/nas-mounts?target_path=${encodeURIComponent(targetPath)}`,
  )
}

// ---- 本番環境 ----

function productionPath(environmentId: number | string, suffix = ''): string {
  return `/api/environments/${segment(environmentId)}/production${suffix}`
}

/** 本番環境の作成を頼む。 */
export function createProduction(environmentId: number): Promise<ProductionSummary> {
  return request<ProductionSummary>('POST', productionPath(environmentId), {})
}

/** 本番環境の詳細を取得する。 */
export function getProduction(environmentId: number | string): Promise<ProductionDetail> {
  return request<ProductionDetail>('GET', productionPath(environmentId))
}

/** 確認のために入力された環境の名前を付けて、本番環境の削除を頼む。 */
export async function deleteProduction(environmentId: number, name: string): Promise<void> {
  await request('DELETE', productionPath(environmentId), { name })
}

/** リリースを頼む。コミットが空なら最新。 */
export function releaseProduction(
  environmentId: number,
  commit: string,
): Promise<ProductionSummary & { uncommitted: boolean }> {
  return request<ProductionSummary & { uncommitted: boolean }>('POST', productionPath(environmentId, '/release'), {
    commit,
  })
}

/** 前の版に戻すことを頼む。 */
export function rollbackProduction(environmentId: number): Promise<ProductionSummary> {
  return request<ProductionSummary>('POST', productionPath(environmentId, '/rollback'), {})
}

/** 再起動を頼む。サービスの名前が空ならすべて。 */
export function restartProduction(environmentId: number, service: string): Promise<ProductionSummary> {
  return request<ProductionSummary>('POST', productionPath(environmentId, '/restart'), { service })
}

/** 本番環境の停止を頼む。 */
export function stopProduction(environmentId: number): Promise<ProductionSummary> {
  return request<ProductionSummary>('POST', productionPath(environmentId, '/stop'), {})
}

/** 本番環境の再開を頼む。 */
export function resumeProduction(environmentId: number): Promise<ProductionSummary> {
  return request<ProductionSummary>('POST', productionPath(environmentId, '/resume'), {})
}

/** 本番の .env の項目の追加と変更を頼む。 */
export function setProductionDotenv(
  environmentId: number,
  name: string,
  value: string,
  isSecret: boolean,
): Promise<ProductionSummary> {
  return request<ProductionSummary>('PUT', productionPath(environmentId, `/dotenv/${segment(name)}`), {
    value,
    is_secret: isSecret,
  })
}

/** 本番の .env の項目の削除を頼む。 */
export function deleteProductionDotenv(environmentId: number, name: string): Promise<ProductionSummary> {
  return request<ProductionSummary>('DELETE', productionPath(environmentId, `/dotenv/${segment(name)}`))
}

/** 本番環境の上限の変更を頼む。 */
export function setProductionLimits(
  environmentId: number,
  memory: number | string,
  cpus: number | string,
): Promise<ProductionSummary> {
  return request<ProductionSummary>('PUT', productionPath(environmentId, '/limits'), { memory, cpus })
}

/** 起動を待つ時間を変える。 */
export function setProductionStartupWait(environmentId: number, minutes: number | string): Promise<ProductionSummary> {
  return request<ProductionSummary>('PUT', productionPath(environmentId, '/startup-wait'), { minutes })
}

/** 本番環境の公開アプリを登録する。 */
export function registerProductionApp(environmentId: number, name: string, port: string): Promise<PublishedApp> {
  return request<PublishedApp>('POST', productionPath(environmentId, '/apps'), { name, port })
}
