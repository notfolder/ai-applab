# isdd のセット

環境の作成画面でチェックを入れると、isdd のスキル（isdd-spec、isdd-build、isdd-reverse-engineering、isdd-setup、isdd-extension など）が入った環境ができるセット。
セットのリポジトリは、このフォルダの `publish.sh` が組み立てて push する。セットのリポジトリを手で編集しない。

| 取り込むもの | セットのリポジトリでの置き場所 | 環境での置き場所 |
|---|---|---|
| GitHub の notfolder/isdd の、指定した版のタグの `skills/` にあるスキル（`SKILL.md` があるディレクトリを丸ごと） | `skills/<スキル名>/` | `~/.agents/skills/<スキル名>/`（`~/.claude/skills/<スキル名>` からリンク） |
| 取り込んだ isdd の版を書いた説明（`publish.sh` が作る） | `README.md` | 置かない |

セットのリポジトリの直下には、`skills/` と `README.md` だけを置く。基盤は、直下にほかのファイルやフォルダがあるセット、`skills/` の直下に `SKILL.md` を持たないものがあるセットを取り込まず、環境をエラーにする。セットの中身は作業フォルダには置かない。

環境の利用者への指示（日本語で応答する、作業フォルダの状態でスキルを選ぶ、など）や最初の会話は、セットには入れない。1 つの環境に 1 つのアプリを作ることと `git init` の案内は、基盤の共通のスキルにある。

## グループ

isdd は、ほかの AI の開発の流れのセット（ai-dlc など）と同時に入れると手順がぶつかる。基盤の設定ファイル（`config/settings.yaml`）の isdd のセットに `group: AI開発フロー` を書き、同じグループのセットと一緒に選べないようにする。

## 作り方と更新のしかた

isdd の新しい版が出たら、版を指定して実行する。中身が前と同じなら push しない。作成済みの環境には反映されず、環境の一覧画面に「セットに新しい版があります」と表示される。

```
sets/isdd/publish.sh <セットのリポジトリの push 先の URL> v2.5.0
```

push 先の URL は、`config/settings.yaml` の isdd のセットの `url` と同じリポジトリを指す（値は設定ファイルから読んで渡し、文書やコミットには書かない）。この Mac の中の Git サーバーに置く場合は、`external/skill-set-repository/local/README.md` の手順で先にリポジトリを作る。

`config/settings.yaml` の `skill_sets` に登録して、`docker compose restart applab` を実行する。

```yaml
skill_sets:
  - name: isdd
    description: 要件定義書と設計書を先に確定してから作る開発方式（isdd v2.5.0）
    url: <セットのリポジトリの URL>
    branch: main
    group: AI開発フロー
```
