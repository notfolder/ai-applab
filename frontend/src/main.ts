// 画面の入口。Vue のアプリを作り、画面のパスの定義と Vuetify を組み込んで表示する。
import { createApp } from 'vue'

import App from './App.vue'
import { vuetify } from './plugins/vuetify'
import { router } from './router'

createApp(App).use(router).use(vuetify).mount('#app')
