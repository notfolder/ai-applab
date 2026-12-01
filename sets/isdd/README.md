# isdd のセット

環境の作成画面で選ぶと、isdd のスキル（isdd-spec、isdd-build、isdd-reverse-engineering、isdd-setup、isdd-extension）が入った環境ができるセット。
セットのリポジトリは、このフォルダの `publish.sh` が組み立てて push する。セットのリポジトリを手で編集しない。

| このフォルダのファイル | セットのリポジトリでの置き場所 | 環境での置き場所 |
|---|---|---|
| GitHub の notfolder/isdd の、指定した版のタグの `skills/isdd-*` | `claude/skills/isdd-*/` | `~/.claude/skills/isdd-*/` |
| `claude/CLAUDE.md`（日本語で応答する、最初の問いには「作りたいアプリの相談をしてください。」とだけ答える、相談を受けたら作業フォルダの状態でスキルを選ぶ、Git リポジトリでなければ `git init` だけ行いリモートは push が要るときに聞く、作業フォルダそのものを 1 つのアプリの Git リポジトリにし、2 つ目のアプリは別の環境で作る） | `claude/CLAUDE.md` | `~/.claude/CLAUDE.md` |
| `first-prompt.md`（利用者の一言「はじめに何をすればよいですか？」） | `first-prompt.md` | 環境を作ったときの最初の会話 |

基盤はセットのリポジトリの `claude/` の中身と `first-prompt.md` だけを読む。作業フォルダには何も置かず、環境を作った直後の作業フォルダは空になる（既存のリポジトリを作業フォルダに clone できるようにするため）。

## 作り方と更新のしかた

isdd の新しい版が出たら、版を指定して実行する。中身が前と同じなら push しない。作成済みの環境には反映されず、環境の一覧画面に「セットに新しい版があります」と表示される。

```
sets/isdd/publish.sh <セットのリポジトリの push 先の URL> v2.5.0
```

この Mac の中の Git サーバー（`external/skill-set-repository/local/README.md`）に置く場合は、先にリポジトリを作る。
この Git サーバーには E2E のテスト用のセット（`applab-test-set.git`。`.env` の `E2E_SET_REPOSITORY_URL`）もある。isdd のセットの push 先にしない。

```
docker exec applab-set-repo sh -c 'git init -q --bare --initial-branch=main /srv/git/isdd-set.git && git -C /srv/git/isdd-set.git config http.receivepack true'
sets/isdd/publish.sh http://127.0.0.1:18095/git/isdd-set.git v2.5.0
```

`config/settings.yaml` の `skill_sets` に登録して、`docker compose restart applab` を実行する。

```yaml
skill_sets:
  - name: isdd
    description: 要件定義書と設計書を先に確定してから作る開発方式（isdd v2.5.0）
    url: http://host.docker.internal:18095/git/isdd-set.git
    branch: main
```
