# 設計の判断: アプリを /workspace/<環境の名前> に置き、clone して環境を作れるようにし、push 済みでなければ本番環境の作成とリリースを断る

変更要件定義書: `.history/20261130-app-folder-clone-and-push-gate/change_requirements.md`
issue: GitHub #5

| 判断 | 承認された内容 | 理由と出典 | 承認日 |
|---|---|---|---|
| 技術選定 | 既存設計を引き継ぐ（基盤は Python と FastAPI、画面は Vue、DB は SQLite、環境と本番環境は Docker のコンテナ）。承認が要る選び直しは無い | 変更要件定義書の技術制約は「変更なし」で、既存設計と矛盾しない | 2026-11-30 |
| 連携ライブラリの採否 | claudecodeui の連携ライブラリは、既存の薄いラッパー（`external/claudecodeui/src`）に、プロジェクトの作成の API（`POST /api/projects/create-project`。フォルダの場所と表示の名前を送る）の呼び出しを 1 つ足す。新しいライブラリは入れない | 既存のラッパーで画面のトークンを扱っている。プロジェクトの作成と worktree の作成は、使い捨てのコンテナで動くことを確かめた（`external/claudecodeui/docs/research.md` の 2026-11-30 の接続テスト） | 2026-11-30 |
| E2E の実行手段 | 既存設計を引き継ぐ（Playwright と pytest。mock モードと real モード） | 変更なし | 2026-11-30 |
| モック方式（E2E のアプリのリポジトリを置く Git サーバー） | git 標準の配信機能（`git http-backend`）のコンテナを E2E に足し、Basic 認証でアクセストークンを確かめる。mock と real の両方のモードで使う。リポジトリは、テストが既定のブランチ `main` の空のリポジトリとして作る | push とリモートの既定のブランチの扱いが git そのものなので、GitLab や GitHub と同じ動きになる。この Mac の中の Git サーバー（`external/skill-set-repository/local/`）と同じ作りで軽い。認証の失敗のシナリオも両方のモードで確かめられる。既存の模擬の Git サーバー（dulwich）は、リモートの既定のブランチを git と同じように知らせるかを確かめていないため採らない。Gitea は DB を持つ重い製品で、基盤はマージリクエストを扱わないため採らない。出典: https://git-scm.com/docs/git-http-backend （確認日 2026-11-30。認証した利用者だけに push を許す設定と Basic 認証の組み合わせ方） | 2026-11-30 |
