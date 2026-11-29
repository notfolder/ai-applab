# 設計の判断: AI に基盤の設定を頼めるようにする

承認が要る設計の判断は無い（既存設計を引き継ぐ）。技術選定、E2E の実行手段、連携ライブラリの採否、模擬のサーバーの方式は、どれも新しく選ばない（依頼者に伝えた日: 2026-11-29）。

| 判断 | 承認された内容 | 理由と出典 | 承認日 |
|---|---|---|---|
| 技術選定 | 既存設計（`docs/detail_design.md` 第 1 章）の技術を引き継ぐ。`applab` コマンドは、今の `nas-mount`（`environment/tools/nas_mount.py`）と同じく Python の標準ライブラリだけで書き、環境ごとの合言葉（`internal_token`）で基盤の環境専用の API を呼ぶ。基盤の側は FastAPI の環境専用の API を広げ、中の処理は画面の API と同じ業務の処理を使う | 変更要件定義書の技術制約は「変更なし」で、既存の技術と矛盾しない | 2026-11-29（承認の要る判断が無いことを伝えた） |
| E2E の実行手段 | 既存の Playwright と pytest（`docs/detail_design.md` 8-3）を引き継ぐ。ブラウザの言語は Playwright のブラウザの文脈ごとの言語の指定で変える | 同上 | 2026-11-29（同上） |
| 連携ライブラリの採否 | 既存の claudecodeui の連携ライブラリ（`external/claudecodeui/src/`）に、利用者の設定の読み書き（`GET` と `PATCH` の `/api/user/preferences`）のメソッドを足す。新しいライブラリは使わない | 同上 | 2026-11-29（同上） |
| 模擬のサーバーの方式 | 既存の模擬の AI サーバーと模擬の Git サーバーを引き継ぐ。claudecodeui は模擬にせず、環境の中の本物を使う | 同上 | 2026-11-29（同上） |

## 実装の前に確かめたこと（変更要件定義書の 1-2 による）

| 確かめたこと | 方法 | 結果 | 確かめた日 |
|---|---|---|---|
| claudecodeui の言語を基盤から書き込めるか | 開発用の基盤で試しの環境を 1 つ作り、claudecodeui の `PATCH /api/user/preferences` に `{"userLanguage": "ja"}` を送った。言語を `en-US` にしたブラウザで初めて開いた | 応答は成功で、画面は日本語で始まった。設定はブラウザの言語ではなく、書き込んだ値が効く。試しの環境は削除した | 2026-11-29 |
| 自動モードで、会話の場所の外のファイルの編集に確認の表示が出るか | 評価用コンテナで Claude Code 2.1.332 を `-p --permission-mode auto` で動かし、会話の場所（`/tmp/applab-probe-cwd`）の外のファイルを編集の機能で書き換えさせた。`/tmp/applab-probe-outside/` と `/mnt/applab-probe/` の 2 か所 | どちらも拒否 0 件で書き換わった。このため `RQ-FT-ALLOW-AUTO-EDIT-ON-NAS` は要件から外した。試しのフォルダと会話の記録は消した | 2026-11-29 |

## claudecodeui の言語について読んで分かったこと（設計の根拠）

- claudecodeui 1.37.11 の画面は 15 の言語を持つ: `en`、`fr`、`es`、`ko`、`zh-CN`、`zh-TW`、`ja`、`ru`、`de`、`tr`、`it`、`id`、`cs`、`he`、`pt-BR`。
- 最初の言語は、利用者の設定 `userLanguage` があればその値、無ければ `en`。ブラウザの言語は見ない。
- 利用者の設定は claudecodeui のデータベース（表 `user_preferences`）に利用者ごとに保存され、`GET /api/user/preferences` で読み、`PATCH /api/user/preferences` で一部の項目だけを書き換える（応答は `{"success": true, "preferences": {...}}`）。認証は、ログインで受け取るトークンを `Authorization: Bearer` で渡す。
