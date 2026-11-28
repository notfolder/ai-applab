import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// 画面のビルドの設定。出力先は dist（基盤のイメージがこのフォルダを配信する）
export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  server: {
    // 手元で画面だけを動かすときに、API を基盤へ中継する
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
