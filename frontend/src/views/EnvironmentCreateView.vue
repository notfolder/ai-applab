<script setup lang="ts">
// 環境の作成画面。名前とセットと、必要なら clone するリポジトリの URL を決めて環境を作る。
// 成功したら環境の一覧画面へ移る。
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { createEnvironment, listSkillSets, shownError, type ShownError, type SkillSet } from '../api'

const router = useRouter()

const name = ref('')
// 選んだセットの名前。空は「選ばない」
const setName = ref('')
// clone するリポジトリの URL。空なら空の環境を作る
const repositoryUrl = ref('')
const skillSets = ref<SkillSet[]>([])
const remaining = ref<number | null>(null)
const maxCount = ref<number | null>(null)
const error = ref<ShownError | null>(null)
const submitting = ref(false)

/** エラーを出す場所。入力欄に結びつくものはその欄の下、それ以外は画面の上。 */
function errorAt(place: 'top' | 'name' | 'set_name' | 'repository_url'): string {
  if (!error.value) {
    return ''
  }
  const known = ['name', 'set_name', 'repository_url']
  const field = error.value.field && known.includes(error.value.field) ? error.value.field : 'top'
  return field === place ? error.value.message : ''
}

async function load(): Promise<void> {
  try {
    const result = await listSkillSets()
    skillSets.value = result.skill_sets
    remaining.value = result.remaining
    maxCount.value = result.max
  } catch (caught) {
    error.value = shownError(caught)
  }
}

async function onSubmit(): Promise<void> {
  if (submitting.value) {
    return
  }
  submitting.value = true
  error.value = null
  try {
    await createEnvironment(name.value, setName.value, repositoryUrl.value)
    await router.push('/environments')
  } catch (caught) {
    error.value = shownError(caught)
  } finally {
    submitting.value = false
  }
}

onMounted(() => void load())
</script>

<template>
  <v-card variant="outlined">
    <v-card-title>環境を作る</v-card-title>
    <v-card-text>
      <form @submit.prevent="onSubmit">
        <v-alert
          v-if="errorAt('top')"
          class="mb-4"
          color="error"
          variant="tonal"
          density="compact"
          data-testid="create-error"
        >
          {{ errorAt('top') }}
        </v-alert>

        <p class="section">
          作れる残りの数:
          <strong data-testid="create-remaining">{{ remaining ?? '' }}</strong>
          <span v-if="maxCount !== null" class="muted">（上限 {{ maxCount }}）</span>
        </p>

        <div class="form-field">
          <label for="create-name">名前（半角の英小文字、数字、ハイフンで 3〜30 文字）</label>
          <input
            id="create-name"
            v-model="name"
            class="text-input"
            type="text"
            autocomplete="off"
            data-testid="create-name"
          />
          <div v-if="errorAt('name')" class="field-error" data-testid="create-error">{{ errorAt('name') }}</div>
        </div>

        <fieldset class="set-choices section">
          <legend class="inline-label">セット</legend>
          <label class="choice">
            <input v-model="setName" type="radio" name="create-set" value="" data-testid="create-set-none" />
            <span>選ばない</span>
          </label>
          <label v-for="skillSet in skillSets" :key="skillSet.name" class="choice">
            <input
              v-model="setName"
              type="radio"
              name="create-set"
              :value="skillSet.name"
              :data-testid="`create-set-${skillSet.name}`"
            />
            <span>
              <span class="set-name">{{ skillSet.name }}</span>
              <span v-if="skillSet.description" class="muted set-description">{{ skillSet.description }}</span>
            </span>
          </label>
          <div v-if="errorAt('set_name')" class="field-error" data-testid="create-error">{{ errorAt('set_name') }}</div>
        </fieldset>

        <div class="form-field">
          <label for="create-repository">clone するリポジトリの URL（空なら空の環境を作ります）</label>
          <input
            id="create-repository"
            v-model="repositoryUrl"
            class="text-input"
            type="text"
            autocomplete="off"
            data-testid="create-repository"
          />
          <div v-if="errorAt('repository_url')" class="field-error" data-testid="create-error">
            {{ errorAt('repository_url') }}
          </div>
        </div>

        <div class="inline-form">
          <v-btn type="submit" color="primary" :disabled="submitting" data-testid="create-submit">作成</v-btn>
          <v-btn variant="text" to="/environments">一覧へ戻る</v-btn>
        </div>
      </form>
    </v-card-text>
  </v-card>
</template>

<style scoped>
.set-choices {
  border: none;
  padding: 0;
}

.set-name {
  font-weight: 500;
}

.set-description {
  display: block;
}
</style>
