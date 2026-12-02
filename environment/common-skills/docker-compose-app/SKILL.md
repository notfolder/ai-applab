---
name: docker-compose-app
description: この環境の中で、複数のコンテナからなるアプリ（Web とデータベース、Web とワーカーなど）を docker compose で作って動かし、公開したいときに使う。公開するポートの書き方、資源の上限、再起動の指定を説明する。
---
# docker compose でのアプリの作り方

この環境の中では `docker` と `docker compose` が使える。環境ごとに専用の Docker が動いていて、ほかの利用者の環境とは分かれている。

## 公開するポートの書き方

- 部門の人に見せるサービスは、compose の `ports` で、この環境のポートとして公開する。左側（環境のポート）は 1024〜65535 にする。

```yaml
services:
  web:
    build: .
    ports:
      - "8000:8000"
    restart: unless-stopped
  worker:
    build: .
    command: python worker.py
    restart: unless-stopped
```

- 公開したポート番号を公開アプリとして登録すると、URL が発行される。持ち主に頼まれたら `applab app add <名前> <ポート番号>` で登録する（`app-publishing` のスキルを参照）。
- `127.0.0.1:8000:8000` のように書くと、関門から届かない。アドレスを付けずに書く。
- データベースなど、外に見せないサービスには `ports` を書かない。サービスどうしは compose のサービス名で通信できる。
- 開いている人を確かめるアプリには、`environment` で `APPLAB_PUBLIC_URL: ${APPLAB_PUBLIC_URL}` を渡す。

## 再起動の指定

- 動かし続けるサービスには `restart: unless-stopped` を付ける。環境を停止して再開したあと、または NAS のマウントの追加などで環境が作り直されたあとに、何も操作しなくても自動で動き出す。
- 付けていないサービスは、環境の再開のあと止まったままになる。
- イメージ、コンテナ、ボリュームは、環境を停止しても作り直しても残り、環境を削除すると消える。

## 資源の上限

- この環境のすべてのコンテナは、環境 1 つあたりの上限（既定はメモリ 4GB、CPU 2 個）の合計の中で動く。超えると、メモリを多く使っているコンテナが止められる。
- メモリを多く使うサービスには、サービスごとの上限を書いて、ほかのサービスを巻き込まないようにする。

```yaml
    deploy:
      resources:
        limits:
          memory: 1g
```

- 使わなくなったイメージとコンテナは `docker system prune` で片付ける。消す前に、何が消えるかを利用者に文章で伝えて確かめる。

## データの置き場所

- 残したいデータは、名前付きのボリュームか、作業フォルダ（`/workspace/<環境の名前>`）の下に置く。
- 本番環境に出すアプリでは、本番のデータ（DB のファイルなど）は名前付きのボリュームに置く。リリースで置き換わるのはアプリの中身のフォルダだけで、名前付きのボリュームは版をまたいで残る。作業フォルダの下のファイルは本番環境には無い。
- NAS のフォルダを使うときは、先に `applab nas add <NAS 側のフォルダ> /mnt/nas/<名前>` でこの環境にマウントし、compose では `/mnt/nas/...` をバインドマウントする（NAS のマウントのスキルを参照）。NAS に接続できていないと、マウント先は書き込めない。

## 本番環境に出すときの書き方

- compose のファイルは、リポジトリの直下に既定の名前（`compose.yaml`、`compose.yml`、`docker-compose.yaml`、`docker-compose.yml` のどれか）で置く。基盤のリリースはこの名前のファイルを使う。
- 本番で値を変えたい調整値（メモリの上限、DB の接続数、プロセスの数など）は、compose のファイルに `${名前}` で書く。値は本番の .env に置く（本番環境の運用のスキルを参照）。

```yaml
    deploy:
      resources:
        limits:
          memory: ${WEB_MEMORY:-512m}
    environment:
      DB_MAX_CONNECTIONS: ${DB_MAX_CONNECTIONS:-20}
```

## うまくいかないとき

- `docker` のコマンドが「Cannot connect to the Docker daemon」で失敗するときは、環境の Docker が起動できていない。環境の詳細画面に「Docker を起動できませんでした」と出ている。利用者に、基盤の画面で環境を停止して再開してもらう。
