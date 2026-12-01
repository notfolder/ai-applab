---
name: git-merge-request
description: 作ったアプリを Git に保管するとき、リポジトリを作る・clone する・push するとき、マージリクエスト（GitHub ではプルリクエスト）を出すときに使う。この環境に入っている git、glab、gh の使い方を説明する。
---
# Git とマージリクエストの使い方

作ったアプリは Git で管理し、変更はマージリクエストを通して取り込む。アプリが業務に定着して IT 部門に引き継ぐときに、レビュー済みの履歴が残っているようにするため。

## この環境に入っているもの

- `git`、`glab`（GitLab 用）、`gh`（GitHub 用）が入っている。
- 利用者が基盤の個人設定に Git の接続先を登録していれば、環境の起動のときに、コミットに載せる名前とメールアドレス、`git` の認証、`glab` か `gh` の認証が設定済みになっている。
- 設定の確かめ方: `git config --global user.name`、GitLab なら `glab auth status`、GitHub なら `gh auth status`。
- 設定されていなければ、利用者に「基盤の個人設定で Git の種類、ホスト名（GitLab のときだけ）、アクセストークン（非公開のリポジトリを使うときと、gh / glab でリポジトリやプルリクエストを作るとき）、名前、メールアドレスを登録し、環境を停止して再開してください」と文章で伝える。アクセストークンを会話に貼ってもらわない。
- Git の接続先は `applab settings git` でも変えられる（持ち主に頼まれたときだけ）。GitLab は `applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス>`、GitHub は `applab settings git --kind github --name <名前> --email <メールアドレス>`（GitHub ではホスト名を付けない）。アクセストークンは任意で、使うときは引数に書かず、作業フォルダの直下の `.env` に `APPLAB_GIT_TOKEN=<アクセストークン>` と書く（`.env` は `.gitignore` に入れる）。反映は、環境を停止して再開したとき。詳しくは `platform-settings` のスキルを参照する。
- アクセストークンを登録していないときは、gh / glab でのプルリクエスト（マージリクエスト）の作成ができない。利用者に、基盤の個人設定でアクセストークンを登録してもらうか、Git のホストの画面でプルリクエストを作ってもらうよう、文章で頼む。

## 作業フォルダの使い方

1. 作業するのは作業フォルダ（/workspace/<環境の名前>）の中だけ。場所は環境変数 `APPLAB_APP_DIR` に入っている。
2. claudecodeui の画面からの clone と新しいプロジェクトの作成は、/workspace に書き込めないので使えない。
3. 既存のリポジトリは、環境の作成画面でリポジトリの URL を指定するか（`applab env create <名前> --repository <URL>`）、空の作業フォルダで `git clone <URL> .` を実行して入れる。
4. claudecodeui の worktree は使える。/workspace/<環境の名前>-worktrees に作られる。環境の削除の前に、worktree の中の Git に保管していない変更も知らされる。

## 進め方

1. 作業フォルダ（/workspace/<環境の名前>）そのものを 1 つのリポジトリにする。1 つの環境では 1 つのアプリだけを作り、2 つ目のアプリは別の環境で作る。
2. 既存のリポジトリは作業フォルダに clone する（作業フォルダ（/workspace/<環境の名前>）が空のときに `git clone <URL> .`）。リポジトリが無ければ、作業フォルダで `git init` してから作る。GitLab は `glab repo create <名前> --private`、GitHub は `gh repo create <名前> --private --source . --remote origin`。作る場所（グループや組織）は、利用者に文章で確かめる。
3. 作業はブランチで行う。`git switch -c <ブランチ名>`。既定のブランチに直接 push しない。
4. 区切りごとにコミットして push する。`git add -A && git commit -m "<何を変えたか>" && git push -u origin <ブランチ名>`。
5. マージリクエストを出す。GitLab は `glab mr create --fill`、GitHub は `gh pr create --fill`。説明には、何のための変更か、どう確かめたかを書く。
6. レビューと取り込みは人が行う。AI が自分でマージしない。

## 守ること

- パスワード、アクセストークン、NAS の中身などの秘密をコミットしない。`.env` は `.gitignore` に入れる。
- 環境を削除すると、作業フォルダも消える。基盤は削除の前に「Git に保管していない変更があります」と知らせるが、消える前に push しておく。push していないコミット、コミットしていない変更、Git で管理していないフォルダが対象になる。
- 利用者への質問は、選択肢を並べて選ばせる機能を使わず、文章で行う。
