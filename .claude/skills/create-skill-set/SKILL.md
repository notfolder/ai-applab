---
name: create-skill-set
description: 基盤の環境の作成画面で選べる「セット」（環境に入れるスキルをまとめた Git リポジトリ。直下は skills/<スキル名>/ と README.md だけ）を新しく作る、または中身を更新する。「セットを作って」「ai-dlc のセットを作りたい」「isdd のセットを新しい版にして」「セットを基盤に登録して」といった依頼で使う。基盤そのもの（src/ など）の変更には使わない。基盤の変更は isdd-spec の変更フローで行う。
---
# セットの作り方

セットは、スキルだけをまとめた Git リポジトリ。利用者は環境を作るときにセットを 0 個以上選び、基盤は選んだセットを環境を作るときに 1 度だけ取り込む。取り込んだあとにセットを更新しても、作成済みの環境には反映されない（環境の一覧画面に「セットに新しい版があります。使うには環境を作り直してください」と表示される）。

基盤がセットをどう読むかの正本は `docs/detail_design.md` の「セットの定義」と「セットのリポジトリの中のファイルの置き方」「環境の中のスキルの置き場所」、処理は `src/applab/services/skill_sets.py`。このスキルと食い違ったら正本に従い、このスキルを直す。

## 1. セットのリポジトリの中身

リポジトリの直下に置けるのは、次の 2 つだけ（Git が使う `.git` を除く）。

| リポジトリの中の場所 | 扱い | 環境での置き場所 |
|---|---|---|
| `skills/<スキル名>/` | 1 つのスキル。フォルダの直下に `SKILL.md`（先頭に `name` と `description`。Agent Skills の公開の仕様の形）を置く。フォルダの中身を丸ごと環境に写す | 環境の利用者の `~/.agents/skills/<スキル名>/`。`~/.claude/skills/<スキル名>` からシンボリックリンクを張る（Claude Code と、Codex など `~/.agents/skills/` を読む道具の両方が読む） |
| `README.md` | セットの説明。基盤は読まない | 置かない |

次のどれかに当たると、基盤はセットを取り込まず、環境をエラーにする（環境の一覧と詳細画面と `applab env show` に理由が出る）。

- 直下に `skills/` と `README.md` 以外のファイルやフォルダがある（`claude/`、`CLAUDE.md`、`first-prompt.md`、`workspace/`、`.gitignore` なども置けない）
- `skills/` が無い、フォルダでない、シンボリックリンクである、中にスキルのフォルダが 1 つも無い
- `skills/` の直下に、`SKILL.md` を持たないフォルダ、ファイル、シンボリックリンクがある
- 同じ環境に入れるほかのセットに、同じ名前のスキルがある
- 共通のスキル（`environment/common-skills/` のフォルダの名前。`app-publishing`、`docker-compose-app`、`git-merge-request`、`nas-mount`、`platform-settings`、`production-operations`）と同じ名前のスキルがある

セットの中身は作業フォルダ（`/workspace/<環境の名前>`）には置かれない。`~/.claude/CLAUDE.md`、エージェントの定義、フックの設定、最初の指示文は、セットでは配れない（道具ごとに形式が違うものを基盤の仕組みに組み込まないため。1 つの環境に 1 つのアプリを作ることと `git init` の案内は、共通のスキルにある）。

## 2. グループ

同時に入れると手順がぶつかるセット（isdd と ai-dlc のような、AI の開発の流れのセット）は、基盤の設定ファイルで同じグループにする。同じグループのセットは、1 つの環境に 1 つだけ選べる（画面とコマンドの両方で、2 つ以上選ぶと「isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）」で断られる）。グループを書かないセットは、ほかのセットといくつでも組み合わせられる。グループの名前は 1〜30 文字で、文字の種類は問わない。

## 3. 中身を書くときに守ること

- **スキルの名前を、共通のスキルや一緒に使われそうなセットのスキルと重ねない。** 重なると環境がエラーになる。名前にセットの名前を前に付ける（例: `isdd-spec`）と重なりにくい。
- **スキルは Agent Skills の公開の仕様の形で書く。** `SKILL.md` の先頭に `name` と `description` を書き、Claude Code に限った書き方（`~/.claude/` の場所を前提にした案内など）をしない。
- **権限の扱いはセットで決めない。** 基盤が環境の利用者の Claude Code の設定に、設定ファイルの `default_permission_mode`（既定は自動モード）を書く。
- **利用者は IT の専門家ではないことがある。** スキルの中の案内では、専門用語に説明を添える。
- **秘密を入れない。** アクセストークン、パスワード、社内のホスト名や IP アドレスをセットに書かない。セットは環境を作る人全員に配られる。
- **環境のイメージに入っている道具だけを前提にする。** Node.js 22、Python 3（標準ライブラリだけ）、git、gh、glab、jq、ripgrep、sqlite3、Docker と compose。ほかの道具が要るスキルは、スキルの中で導入の手順を説明する。今の一覧は `environment/Dockerfile`。
- **スキルを外部から取り込むときは、版を固定する。** タグかコミットを指定して取得し、取り込んだ版をセットの `README.md` に書く。
- **シンボリックリンクに頼らない。** 基盤はスキルのフォルダの中のシンボリックリンクをリンクのまま写し、リンク先を読まない。

## 4. 作る手順

1. **組み立てのスクリプトを `sets/<セットの名前>/` に作る。** セットのリポジトリを手で編集せず、スクリプトで組み立てて push する。外部のスキルの新しい版を取り込むときに、同じ手順を繰り返せるようにするため。見本は `sets/isdd/publish.sh`。スクリプトは次をする。
   - 取り込むスキルを、版を指定して一時フォルダに取得する。
   - セットのリポジトリを clone し、前の版の中身を消してから、直下に `skills/<スキル名>/` と `README.md` だけを入れ直す（消えたスキルを残さないため）。
   - 中身が前の版と同じならコミットも push もしない（同じ中身で版だけが変わると、環境の一覧画面に新しい版の知らせが出てしまう）。
2. **セットのリポジトリを用意する。** 置き場所はユーザーに確かめる。この Mac の中の Git サーバー（コンテナ `applab-set-repo`）に置くなら、`external/skill-set-repository/local/README.md` の手順で空のリポジトリを作る。
3. **スクリプトを実行して push する。** push はユーザーの承認を得てから行う。2 回続けて実行し、2 回目が「push しません」になることを確かめる。
4. **基盤に登録する。** `config/settings.yaml`（Git の管理外）の `skill_sets` に 1 件足し、`docker compose restart applab` を実行する。設定ファイルに書いた順が、作成画面と `applab set list` の並びになる。
   ```yaml
   skill_sets:
     - name: <1〜30 文字。作成画面に出る名前>
       description: <1〜200 文字。作成画面に出る説明>
       url: <基盤のコンテナから取得できる URL>
       branch: main
       # 同時に入れると手順がぶつかるセットだけ。同じグループのセットは 1 つの環境に 1 つだけ選べる
       # group: <1〜30 文字。例: AI開発フロー>
       # アクセストークンが要るときだけ。値は .env に書き、ここには環境変数の名前を書く
       # token_env: <環境変数の名前>
   ```
   URL とトークンの値を、文書、コード、会話、コミットに書かない（プロジェクトの `CLAUDE.md` の決まり）。
5. **基盤と同じ形の検査で、取り込めるかを確かめる。** 基盤のコンテナの中で、セットを一時フォルダに取得し、基盤と同じ関数でリポジトリの形とスキルの名前の重複を確かめる。環境は作らない。
   ```
   docker exec applab-applab python -c '
   import os, tempfile
   from applab.config import Settings
   from applab.services.skill_sets import find_duplicate_skill_name, validate_skill_set_repository
   from git_repository_client import GitRepositoryClient
   s = Settings.load()
   entry = s.find_skill_set("<セットの名前>")
   common = sorted(os.listdir(s.common_skills_dir))
   with tempfile.TemporaryDirectory() as d:
       checkout = os.path.join(d, "set")
       print(GitRepositoryClient().clone_shallow(entry.url, entry.branch or None, entry.token, checkout))
       result = validate_skill_set_repository(checkout, entry.name)
       print(result)
       if isinstance(result, list):
           print(find_duplicate_skill_name([(entry.name, result)], common) or "重複なし")
   '
   ```
   取り込んだコミットの識別子、スキルの名前の一覧、「重複なし」が出ることを見る。文言が出たら、その文言のとおりにリポジトリを直す。一緒に選ばれそうなセットがあれば、`find_duplicate_skill_name` にそのセットの名前とスキルの一覧も並べて渡し、重ならないことを確かめる。
6. **画面で確かめるのはユーザーに頼む。** 作成画面でセットにチェックを入れて環境を作り、環境の中の `~/.agents/skills/` にスキルのフォルダがあり、`~/.claude/skills/` に同じ名前のシンボリックリンクがあって `~/.agents/skills/` の同じ名前のフォルダを指していることを見てもらう（環境の画面の「Shell」で `ls -la ~/.agents/skills ~/.claude/skills` を実行する）。
7. **記録する。** `sets/<セットの名前>/README.md` に作り方と更新のしかたを書き、`.history/BACKLOG.md` に画面での確認を残作業として足す。

## 5. 更新する手順

1. スクリプトに渡す版を変えるか、スクリプトを直す。
2. ユーザーの承認を得てから、スクリプトを実行して push する。設定ファイルは変えない（URL とブランチが同じなら、基盤は次に環境を作るときに新しい版を取り込む）。
3. 手順 4 の 5 と同じ方法で、新しい版を取り込めるかを確かめる。
