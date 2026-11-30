# 調査レポート: Docker

## 1. システム概要

- システム名: Docker（ディレクトリ名は `docker`）。本番は Linux サーバーの Docker、開発は Mac の OrbStack（Docker の版は 29.8.2）
- 役割: 環境のコンテナの作成、起動、停止、作り直し、削除と、保存領域、ネットワーク、ポートの公開を受け持つ
- API の種類: REST（Docker Engine API）。サーバー上のソケット経由で使う
- 公式ドキュメント: https://docs.docker.com/reference/api/engine/

## 2. 接続と認証

- 接続先: サーバー上の Docker のソケット
- 認証方式: ソケットを読み書きできる権限。ソケットを使える者は、サーバー全体を操作できるのと同じである
- 必要な環境変数: 無い

## 3. 接続テストの結果

実行日時: 2026-11-28（開発用の Mac）

| 確かめたこと | 方法 | 結果 |
|---|---|---|
| claudecodeui と Claude Code を入れたイメージを作り、起動できるか | `claudecodeui-eval/` の Dockerfile と compose.yaml | できた |
| ポートを特定のアドレスだけに公開できるか | 有線 LAN のアドレスを指定して公開 | できた。ほかのアドレスからは届かなかった |
| コンテナを作り直しても保存領域のデータが残るか | 環境変数を足してコンテナを作り直す | 残った（認証データベース、ログインの情報） |
| コンテナから LAN 上の機器に届くか | コンテナから各機器へ接続 | macOS の「ローカルネットワーク」で OrbStack を許可したあとは届いた（NAS の調査レポートを参照） |

入れ子の Docker の接続テスト（2026-11-28、開発用の Mac。Docker の版は 29.8.2、入れ子の Docker の版は 29.10.1）:

| 確かめたこと | 方法 | 結果 |
|---|---|---|
| 特権を与えたコンテナの中で Docker が動くか | 公式イメージ `docker:dind` を特権付きで起動 | 動いた |
| 入れ子の Docker で compose のアプリが動くか | Web とワーカーの 2 つのコンテナを、再起動の指定を付けて起動 | 動いた |
| compose が公開したポートに外から届くか | 同じ Docker ネットワークの別のコンテナから、外側のコンテナのアドレスの公開ポートへ接続 | 届いた |
| 外側のコンテナのメモリ上限が入れ子のコンテナに効くか | 上限 512MB の中で、入れ子のコンテナにメモリを確保させ続ける | 入れ子のコンテナだけが強制終了され（終了コード 137）、外側のコンテナは動き続けた |
| 停止して再開したあと、アプリが自動で動き出すか | 外側のコンテナを停止して起動 | 2 つのコンテナが自動で動き出し、公開ポートに届いた |
| 作り直したあと、データが残りアプリが動き出すか | 入れ子の Docker のデータを名前付きの保存領域に置き、外側のコンテナを削除して作り直す | イメージとコンテナが残り、自動で動き出し、公開ポートに届いた |
| 特権なしで動かせるか（参考。採用しない） | 公式イメージ `docker:dind-rootless` を、仮想ネットワーク装置を渡し、システムコールの制限・AppArmor・`/proc` の覆いを外して起動 | 動いた。公式の手順ではない |
| Sysbox が使えるか（参考。採用しない） | Docker の実行方式の一覧を見る | 使えない（標準の `runc` だけ） |

テストで作ったコンテナ、保存領域、イメージは削除した。

実現できるかの判定: できる。要件に進める。関門の中継、環境どうしの通信の遮断、SMB 共有のコンテナは試していないが、どれも Docker とリバースプロキシ、Samba の標準の機能である。

## 4. オペレーション一覧

| オペレーション名 | エンドポイント | メソッド | 主要パラメータ | レスポンス概要 |
|---|---|---|---|---|
| コンテナの作成 | `/containers/create` | POST | イメージ、環境変数、保存領域、ネットワーク、資源の上限 | コンテナの識別子 |
| コンテナの起動、停止 | `/containers/{id}/start`、`/containers/{id}/stop` | POST | 識別子 | 成否 |
| コンテナの削除 | `/containers/{id}` | DELETE | 識別子 | 成否 |
| コンテナの状態の取得 | `/containers/{id}/json` | GET | 識別子 | 状態 |
| コンテナの中でのコマンドの実行 | `/containers/{id}/exec` | POST | 識別子、コマンド | 実行の結果 |
| 保存領域の作成、削除 | `/volumes/create`、`/volumes/{name}` | POST、DELETE | 名前、種類とマウントの指定 | 成否 |
| ネットワークの作成、削除 | `/networks/create`、`/networks/{id}` | POST、DELETE | 名前 | 成否 |
| コンテナの上限の変更（本番環境の変更で足した） | `/containers/{id}/update` | POST | `Memory`、`MemorySwap`、`NanoCpus` | 警告の一覧。動いているコンテナのまま上限が変わる |
| コンテナの中でのコマンドの実行と、標準出力のファイルへの書き出し（本番環境の変更で足した） | `/containers/{id}/exec`、`/exec/{id}/start`、`/exec/{id}/json` | POST、POST、GET | 識別子、コマンド、利用者、作業フォルダ | 標準出力と標準エラー出力の多重化された流れ（docker-py の `demux=True` で分ける）と、終了コード |
| Docker Engine API の口への生の接続（本番環境の変更で足した） | unix ソケット | ― | ソケットの場所 | 読み書きの組。HTTP の要求と応答のバイト列をそのまま流す |

本番環境の変更で足した操作の出典（確認日 2026-11-30）:

- コンテナの上限の変更: Docker Engine API v1.47 の「Update a container」（https://docs.docker.com/reference/api/engine/version/v1.47/#tag/Container/operation/ContainerUpdate ）。docker-py の `APIClient.update_container` は `NanoCpus` を受け取らない（https://docker-py.readthedocs.io/en/stable/api.html#docker.api.container.ContainerApiMixin.update_container ）ので、同じエンドポイントに `NanoCpus` を含む本文を送る。作成のときに `NanoCpus` で上限を付けたコンテナを `CpuQuota` で変えると Docker が断るため
- 標準出力のファイルへの書き出し: docker-py の `APIClient.exec_start(stream=True, demux=True)`（https://docker-py.readthedocs.io/en/stable/api.html#docker.api.exec_api.ExecApiMixin.exec_start ）
- 生の接続: Python の標準ライブラリ `asyncio.open_unix_connection`（https://docs.python.org/3/library/asyncio-stream.html#asyncio.open_unix_connection ）

## 5. 連携先のデータ構造

DB は持たない。

| エンティティ名 | Create | Read（一覧） | Read（詳細） | 検索 | Update | Delete | 備考 |
|---|---|---|---|---|---|---|---|
| コンテナ | ○ | ○ | ○ | × | × | ○ | 設定の変更は作り直しで行う |
| 保存領域 | ○ | ○ | × | × | × | ○ | 環境の削除のときに消す |
| ネットワーク | ○ | ○ | × | × | × | ○ | |

## 6. 制限事項

- 動いているコンテナに、保存領域のマウントやポートの公開を後から足せない。変えるにはコンテナを作り直す。
- ソケットを基盤に渡すと、基盤はサーバー全体を操作できる。基盤のコンテナ以外にはソケットを渡さない。
- Mac（OrbStack）では、コンテナから LAN 上の機器への通信が macOS の許可に左右される。
- コンテナの中で Docker を動かすには、公式の方法では特権（`--privileged`）が要る。公式文書は特権について「Containers in this mode can get a root shell on the host and take control over the system」と書いている（https://docs.docker.com/reference/cli/docker/container/run/ 、確認日 2026-11-28）。依頼者はこれを了承して特権を与える方式を選んだ。
- 入れ子の Docker のデータの置き場所（`/var/lib/docker`）は、名前付きの保存領域にする。コンテナの書き込み層の上には置けない（overlay の上に overlay を重ねられないため）。
- 公式イメージ `docker:dind` の説明は、特権付きのコンテナにサーバーのネットワークをそのまま使わせること（`--network=host`）を禁じている（https://github.com/docker-library/docs/blob/master/docker/content.md 、確認日 2026-11-28）。
- Docker 29 の新規の導入では、イメージの保存方式の既定が containerd image store に変わった（https://docs.docker.com/engine/release-notes/29/ 、確認日 2026-11-28）。

## 7. 既存ライブラリの候補

Python 向けの候補（確認日 2026-11-28）。採否は設計で決める。

| 候補 | メンテナンス状況 | スター数・月間ダウンロード数 | ライセンス | 対象 API のカバレッジ | 認証方式サポート | 型定義 | テスタビリティ | 出典 |
|---|---|---|---|---|---|---|---|---|
| docker（docker-py） | 7.2.0（2026-07-09）。最終コミット 2026-11-19。Docker 社の配下。7.1.0 から約 2 年空いた | 7,223・約 1.56 億 | Apache-2.0 | コンテナ、保存領域（ドライバーの指定は辞書をそのまま渡す）、特権、メモリと CPU の上限、保存領域の中のフォルダだけのマウント（7.2.0 から）。既定の API は 1.45 | ソケットへの接続 | 本体に無い。別配布の types-docker 7.2.0.20261122 で補う | 専用の差し替え機構は未確認 | https://pypi.org/pypi/docker/json 、https://github.com/docker/docker-py/releases/tag/7.2.0 、https://pypi.org/pypi/types-docker/json |
| aiodocker | 0.27.0（2026-05-27）。最終コミット 2026-06-04。約半年動きが無い。公式ではない | 538・約 193 万 | Apache-2.0 | 作成の指定を Engine API の JSON のまま渡す作り。個別の動作は未確認 | ソケットへの接続。API の版は自動 | あり（一部のメソッドに型注釈が無い） | 未確認 | https://pypi.org/pypi/aiodocker/json 、https://github.com/aio-libs/aiodocker |
| python-on-whales | 0.81.0（2026-03-09）。最終コミット 2026-10-15 | 715・約 391 万 | MIT | Engine API を呼ばず、Docker の CLI を呼び出す。CLI（約 50MB）が実行環境に要る | CLI に任せる | あり | 呼び出すバイナリを差し替えられる | https://gabrieldemarmiesse.github.io/python-on-whales/ |
| httpx でソケットへ直接送る | httpx 0.29.0（2026-11-26） | 15,865・約 8.3 億 | BSD-3-Clause | すべての操作を自分で REST として組み立てる | 低水準の API でだけ Unix ソケットに接続できる | あり | 本体に差し替え用の `MockTransport` がある | https://www.python-httpx.org/advanced/transports/ |

保存領域の中のフォルダだけのマウントは Engine API 1.45 以降で、マウントの前にそのフォルダが存在している必要がある（https://docs.docker.com/engine/storage/volumes/ ）。
