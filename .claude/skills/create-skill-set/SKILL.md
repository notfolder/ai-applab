---
name: create-skill-set
description: 基盤の環境の作成画面で選べる「セット」（環境に入れるスキル、エージェント、CLAUDE.md、フックの設定、最初の指示文をまとめた Git リポジトリ）を新しく作る、または中身を更新する。「セットを作って」「ai-dlc のセットを作りたい」「isdd のセットを新しい版にして」「セットを基盤に登録して」といった依頼で使う。基盤そのもの（src/ など）の変更には使わない。基盤の変更は isdd-spec の変更フローで行う。
---
# セットの作り方

セットは、環境を作るときに基盤が 1 度だけ取り込む Git リポジトリ。取り込んだあとにセットを更新しても、作成済みの環境には反映されない（環境の一覧画面に「セットに新しい版があります。使うには環境を作り直してください」と表示される）。

基盤がセットをどう読むかの正本は `docs/detail_design.md` の「セットの定義」と「セットのリポジトリの中のファイルの置き方」、処理は `src/applab/services/skill_sets.py`。このスキルと食い違ったら正本に従い、このスキルを直す。

## 1. セットのリポジトリの中身

基盤が読むのは次の 2 つだけ。どちらも無くてよい。ほかのファイルとフォルダ（README.md など）は環境に配置されない。

| リポジトリの中の場所 | 環境での置き場所 | 中に置くもの |
|---|---|---|
| `claude/` | 環境の利用者の設定フォルダ `/home/node/.claude/` | `skills/<スキル名>/SKILL.md`、`agents/<名前>.md`、`CLAUDE.md`、`settings.json`（フックの設定） |
| `first-prompt.md` | 配置しない | 最初の指示文。環境を作ったときに、基盤がこの文章で最初の会話を始める。無ければ会話を始めない |

作業フォルダ（`/workspace`）には何も置かれず、環境を作った直後の作業フォルダは空で始まる。リポジトリに作業フォルダ用のフォルダを作っても基盤は読まない。作業フォルダそのものが 1 つのアプリの Git リポジトリになり、既存のリポジトリを作業フォルダに clone できるようにするため。作業フォルダに置きたい指示（`CLAUDE.md`、`AGENTS.md` など）は、`claude/CLAUDE.md` に書くか、最初の指示文で AI に作らせる。

## 2. 中身を書くときに守ること

- **共通のスキルと同じ名前を使わない。** 基盤は、セットを配置したあとに共通のスキル（`app-publishing`、`docker-compose-app`、`git-merge-request`、`nas-mount`、`platform-settings`）を `~/.claude/skills/` に複製するので、同じ名前のスキルは上書きされる。今の一覧は `environment/common-skills/` にある。
- **作業フォルダそのものをアプリの Git リポジトリにするよう指示する。** 最初の指示文と `claude/CLAUDE.md` で、作業フォルダ（`/workspace`）そのものを 1 つのアプリの Git リポジトリにすること、作業フォルダの下にアプリごとのフォルダを作らないこと、既存のリポジトリは作業フォルダに clone すること（`git clone <URL> .`）、2 つ目のアプリは別の環境で作ることを指示する（共通のスキル `platform-settings` の「1 つの環境では 1 つのアプリだけを作る」と同じ決まり）。
- **`claude/settings.json` の `permissions.defaultMode` は基盤が書き換える。** 基盤は設定ファイルの `default_permission_mode`（既定は自動モード）を書き込み、フックなどほかの設定は残す。権限の扱いはセットで決めない。
- **最初の会話は「計画だけ」の権限で始まる。** 最初の指示文でファイルを作らせたり、コマンドを実行させたりしても、AI は実行できない。利用者への質問や案内にする。
- **最初の指示文で要件定義などの作業を自動で始めない。** 利用者は、会話ごとに別の作業を進めるので、最初の会話では何から始めるかを聞くのにとどめる（`RQ-FT-START-FIRST-CONVERSATION` を決めたときの依頼者の判断）。
- **利用者は IT の専門家ではないことがある。** 最初の指示文と CLAUDE.md で、専門用語に説明を添え、質問は文章でするように指示する（選択肢を並べて選ばせる機能は使わない。共通のスキル `git-merge-request` と同じ扱い）。
- **秘密を入れない。** アクセストークン、パスワード、社内のホスト名や IP アドレスをセットに書かない。セットは環境を作る人全員に配られる。
- **環境のイメージに入っている道具だけを前提にする。** Node.js 22、Python 3（標準ライブラリだけ）、git、gh、glab、jq、ripgrep、sqlite3、Docker と compose。ほかの道具が要るスキルは、スキルの中で導入の手順を説明する。今の一覧は `environment/Dockerfile`。
- **スキルを外部から取り込むときは、版を固定する。** タグかコミットを指定して取得し、取り込んだ版をセットの `README.md` に書く。

## 3. 作る手順

1. **組み立てのスクリプトを `sets/<セットの名前>/` に作る。** セットのリポジトリを手で編集せず、スクリプトで組み立てて push する。外部のスキルの新しい版を取り込むときに、同じ手順を繰り返せるようにするため。見本は `sets/isdd/publish.sh`。中身の元のファイル（`first-prompt.md`、`claude/CLAUDE.md` など）も同じフォルダに置く。スクリプトは次をする。
   - 取り込むスキルを、版を指定して一時フォルダに取得する。
   - セットのリポジトリを clone し、前の版の中身を消してから入れ直す（消えたスキルを残さないため）。
   - 中身が前の版と同じならコミットも push もしない（同じ中身で版だけが変わると、環境の一覧画面に新しい版の知らせが出てしまう）。
2. **セットのリポジトリを用意する。** 置き場所はユーザーに確かめる。この Mac の中の Git サーバー（コンテナ `applab-set-repo`。`external/skill-set-repository/local/README.md`）に置くなら、空のリポジトリを作る。
   ```
   docker exec applab-set-repo sh -c 'git init -q --bare --initial-branch=main /srv/git/<名前>-set.git && git -C /srv/git/<名前>-set.git config http.receivepack true'
   ```
   この Mac から push するときの URL は `http://127.0.0.1:18095/git/<名前>-set.git`、基盤のコンテナから取得するときの URL は `http://host.docker.internal:18095/git/<名前>-set.git`。
3. **スクリプトを実行して push する。** 2 回続けて実行し、2 回目が「push しません」になることを確かめる。
4. **基盤に登録する。** `config/settings.yaml`（Git の管理外）の `skill_sets` に 1 件足し、`docker compose restart applab` を実行する。
   ```yaml
   skill_sets:
     - name: <1〜30 文字。作成画面に出る名前>
       description: <1〜200 文字。作成画面に出る説明>
       url: <基盤のコンテナから取得できる URL>
       branch: main
       # アクセストークンが要るときだけ。値は .env に書き、ここには環境変数の名前を書く
       # token_env: <環境変数の名前>
   ```
   URL とトークンの値を、文書、コード、会話、コミットに書かない（プロジェクトの `CLAUDE.md` の決まり）。この Mac の中の Git サーバーの URL は例外として書いてよい（`README.md` に書いてある）。
5. **基盤と同じ処理で取り込めるかを確かめる。** 基盤のコンテナの中で、セットを一時フォルダに取り込む。環境は作らない。
   ```
   docker exec applab-applab python -c '
   import tempfile, os
   from applab.config import Settings
   from applab.services.skill_sets import SkillSetService
   from git_repository_client import GitRepositoryClient
   s = Settings.load()
   svc = SkillSetService(s, GitRepositoryClient())
   print(svc.list_sets())
   with tempfile.TemporaryDirectory() as d:
       home = os.path.join(d, "home"); os.makedirs(home)
       version, prompt = svc.apply_skill_set(s.find_skill_set("<セットの名前>"), home)
       print(version)
       for root, _, files in os.walk(d):
           for f in files: print(os.path.relpath(os.path.join(root, f), d))
       print(prompt)
   '
   ```
   一覧にセットがあること、置きたいファイルが `home/.claude/` にあること、最初の指示文が読めていることを見る。
6. **画面で確かめるのはユーザーに頼む。** 作成画面でセットを選んで環境を作り、最初の会話と配置されたファイルを見てもらう。最初の会話には、環境を作った利用者の AI の接続設定が使われるため。
7. **記録する。** `sets/<セットの名前>/README.md` に作り方と更新のしかたを書き、`.history/BACKLOG.md` に画面での確認を残作業として足す。

## 4. 更新する手順

1. `sets/<セットの名前>/` の元のファイルか、スクリプトに渡す版を変える。
2. スクリプトを実行して push する。設定ファイルは変えない（URL とブランチが同じなら、基盤は次に環境を作るときに新しい版を取り込む）。
3. 手順 3 の 5 と同じ方法で、新しい版を取り込めるかを確かめる。
