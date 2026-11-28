// Vuetify の初期設定。使う部品だけを登録する。
// アイコンのフォントは読み込まない（社内ネットワークだけで動かすため、アイコンを使う部品は使わない）。
import 'vuetify/styles'

import { createVuetify } from 'vuetify'
import {
  VAlert,
  VApp,
  VAppBar,
  VAppBarTitle,
  VBtn,
  VCard,
  VCardActions,
  VCardText,
  VCardTitle,
  VContainer,
  VDialog,
  VMain,
  VSpacer,
  VTable,
} from 'vuetify/components'

export const vuetify = createVuetify({
  components: {
    VAlert,
    VApp,
    VAppBar,
    VAppBarTitle,
    VBtn,
    VCard,
    VCardActions,
    VCardText,
    VCardTitle,
    VContainer,
    VDialog,
    VMain,
    VSpacer,
    VTable,
  },
  theme: {
    defaultTheme: 'light',
  },
})
