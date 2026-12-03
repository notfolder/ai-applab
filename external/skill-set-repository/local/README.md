# この Mac の中のセットのリポジトリ

開発用の基盤が取り込むセット（isdd のセットなど）の Git リポジトリを、この Mac の中で配信する。
git 標準の配信機能（`git http-backend`）を使う。E2E のテスト用のセットは、ここではなく E2E の Git サーバー（compose のサービス `app-git`）に置く（mock と real の両方のモード）。

起動:

```
docker build -t applab-set-repo external/skill-set-repository/local
docker run -d --name applab-set-repo --restart unless-stopped -p 127.0.0.1:18095:8000 -v applab-set-repo:/srv/git applab-set-repo
```

空のリポジトリを作る（`<名前>` はセットのリポジトリの名前）:

```
docker exec applab-set-repo sh -c 'git init -q --bare --initial-branch=main /srv/git/<名前>.git && git -C /srv/git/<名前>.git config http.receivepack true'
```

基盤の設定ファイル（`config/settings.yaml`）のセットの `url` には、コンテナからこの Mac を指す名前 `host.docker.internal` の URL を書く（値は設定ファイルにだけ書く）。

片付け: `docker rm -f applab-set-repo && docker volume rm applab-set-repo`（セットのリポジトリも消える）
