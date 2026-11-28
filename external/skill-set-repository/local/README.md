# E2E の real モード用の、この Mac の中のセットのリポジトリ

セットのリポジトリが決まるまでの間、E2E の real モードで使う本物の Git リポジトリを、この Mac の中で配信する。
模擬のサーバーではなく、git 標準の配信機能（`git http-backend`）を使う。

起動:

```
docker build -t applab-set-repo external/skill-set-repository/local
docker run -d --name applab-set-repo --restart unless-stopped -p 127.0.0.1:18095:8000 -v applab-set-repo:/srv/git applab-set-repo
```

`.env` に次を書く（コンテナからは、この Mac を指す名前 `host.docker.internal` で届く）。

```
E2E_SET_REPOSITORY_URL=http://host.docker.internal:18095/git/applab-test-set.git
```

片付け: `docker rm -f applab-set-repo && docker volume rm applab-set-repo`
