# 環境の中で `docker compose up` を使えるようにする方式の公式情報調査

確認日はすべて 2026-11-28。読み取りだけを行い、ファイル作成・コンテナ起動・コード変更はしていない。採否の判断は書いていない。

凡例: 「公式記述」は公式ドキュメント・公式リポジトリで確かめた内容。「導出」は公式記述から論理的に導いたもので実機では確かめていない内容。「未確認」は今回確かめられなかった内容。
一部のページは要約経由で読んだため、引用文は原文の該当箇所を抜粋したもの。要件定義書に引用する前に原文で照合してほしい。

## 0. 全方式に共通する事実

| 事項 | 内容 | 出典 |
|---|---|---|
| Docker Engine の最新版 | 29.10.1(2026-11-24)。29.0.0 は 2025-11-10 | https://docs.docker.com/engine/release-notes/29/ |
| Docker 29 の既定ストレージ | 新規インストールでは containerd image store が既定(`docker info` の表示は `overlayfs` / `io.containerd.snapshotter.v1`)。アップグレードした環境は従来のドライバーのまま。`userns-remap` を設定したデーモンには適用されない | 同上、https://docs.docker.com/engine/storage/drivers/select-storage-driver/ |
| `--privileged` の公式注意書き | 「the container can then do almost everything that the host can do」「A container with `--privileged` is not a securely sandboxed process.」「Containers in this mode can get a root shell on the host and take control over the system.」 | https://docs.docker.com/reference/cli/docker/container/run/ |
| Docker ソケットの公式注意書き | 「only trusted users should be allowed to control your Docker daemon」。ホストの `/` をコンテナにマウントでき「the container can alter your host filesystem without any restriction」 | https://docs.docker.com/engine/security/ |
| overlay2 を置けるファイルシステム | xfs(ftype=1)、ext4、btrfs など。fuse-overlayfs と vfs は任意。vfs は「Performance is poor, and not generally recommended for production use」 | https://docs.docker.com/engine/storage/drivers/select-storage-driver/ |
| cgroup v2 の上限の継承 | 「The restrictions set closer to the root in the hierarchy can not be overridden from further away.」。環境のコンテナに付けた上限は、その cgroup の下で動く入れ子のコンテナ全体の合計に効く(導出) | https://docs.kernel.org/admin-guide/cgroup-v2.html |
| OrbStack の構造 | Docker エンジンと Linux マシンが 1 つの軽量 VM で動き、カーネルを共有する。公式ドキュメント(architecture、docker)には、入れ子の Docker・privileged・rootless・user namespace・独自ランタイムの記述がない | https://docs.orbstack.dev/architecture 、https://docs.orbstack.dev/docker/ |
| OrbStack の Docker 設定 | `orb config docker` または `~/.orbstack/config/docker.json` で daemon.json を編集できる。独自ランタイムを登録できるかは記述なし | https://docs.orbstack.dev/docker/ |

## 1. 環境のコンテナを `--privileged` にして中で dockerd を動かす(docker:dind)

| 項目 | 内容 |
|---|---|
| 必要な権限・設定 | 環境のコンテナに `--privileged`。ホスト側の追加導入はなし。公式 README: 「`--privileged` is required for Docker-in-Docker to function properly, but it should be used with care as it provides full access to the host environment」 |
| セキュリティ上の性質 | 共通事項の `--privileged` の注意書きがそのまま当たる。環境の中のプロセスが root を取れば、ホストとほかの環境に手が届く。README は `--network=host` との併用も禁じている(ホストの Docker の iptables チェーンを消すため) |
| Linux サーバー | 動く(公式イメージの標準の使い方) |
| Mac の OrbStack | 公式ドキュメントに記述なし。OrbStack の issue #1438 で開発者が「`docker:dind` … runs a nested instance of Docker Engine」と説明しており、リリースノートに privileged コンテナの修正が複数ある。動作保証の記述は未確認 |
| データを残せるか | 公式 Dockerfile が `VOLUME /var/lib/docker` を宣言している。README はホストのディレクトリや名前付きボリュームを `/var/lib/docker` に付ける方法を案内している。ボリュームにすれば overlayfs の上に overlayfs を重ねる問題を避けられる(gVisor の公式文書: 「Linux does not permit overlay-on-overlay mounts」) |
| 公開ポート | 中の dockerd は環境のコンテナのネットワーク名前空間で動くので、compose が公開したポートは環境のコンテナ自身のポートとして現れる(導出) |
| 上限 | 環境のコンテナの cgroup 上限が入れ子全体に効く(導出。cgroup v2 の場合) |
| 保守・最新版 | docker 公式イメージ 29.10.1。同梱 compose 5.8.1、buildx 0.39.1 |
| 出典 | https://github.com/docker-library/docs/blob/master/docker/content.md 、https://github.com/docker-library/docker/blob/master/29/dind/Dockerfile |

## 2. rootless の dockerd を環境の中で動かす(docker:dind-rootless、rootlesskit)

| 項目 | 内容 |
|---|---|
| 公式は `--privileged` を要求しているか | 要求している。Docker Hub の説明: 「just like the regular `dind` images, `--privileged` is required for Docker-in-Docker to function properly … which is a security issue that needs to be treated appropriately」。Docker 公式ドキュメント: 「`--privileged` is required for disabling seccomp, AppArmor, and mount masks.」。この変種は今も「experimental」と書かれている |
| `--privileged` なしの条件 | dockerd についての公式の手順は見つからなかった(未確認)。同じ rootlesskit を使う BuildKit の公式文書は `--security-opt seccomp=unconfined`、`--security-opt apparmor=unconfined`、`--security-opt systempaths=unconfined`、`--device /dev/fuse` を挙げ、`--privileged` を「almost safe for rootless」と書いている。ただし BuildKit は入れ子のコンテナ用ネットワークを作らないので、dockerd にそのまま当てはまるかは未確認 |
| /dev/net/tun | 公式 Dockerfile のコメントに rootlesskit が `ip tuntap add name tap0` を実行するとある。`--privileged` なしでは `/dev/net/tun` を渡す必要があると考えられる(導出、未確認) |
| user namespace・newuidmap | ホスト(ここでは環境のコンテナ)に `newuidmap`/`newgidmap` と、`/etc/subuid`・`/etc/subgid` に 65,536 個以上の割り当てが要る。公式イメージは uid 1000 の `rootless` ユーザーに `100000:65536` を設定済み。ホストカーネルで非特権 user namespace が使えることが前提(Ubuntu 24.04 系では `kernel.apparmor_restrict_unprivileged_userns` の制限に触れる記述あり) |
| ストレージドライバー | 対応は overlay2(カーネル 5.11 以降のみ)、fuse-overlayfs(4.18 以降)、btrfs、vfs。fuse-overlayfs は 5.11 以降では不要とされる。containerd image store と rootless の組み合わせの制約は未確認(OrbStack の issue #2429 に rootless で `overlayfs` snapshotter が動いている利用者の出力例あり) |
| 上限(メモリ・CPU) | 中の `docker run --memory` などは「only when running with cgroup v2 and systemd」。cgroup ドライバーが `none` のときは「rootless mode ignores the cgroup-related `docker run` flags」。systemd のないコンテナの中では入れ子のコンテナごとの上限は効かない見込み。環境のコンテナ全体への上限は外側の Docker が付けるので効く(導出) |
| 未対応機能 | AppArmor、Checkpoint、Overlay network、SCTP ポートの公開 |
| セキュリティ上の性質 | dockerd と入れ子のコンテナは uid 1000 の user namespace の中で動く。ただし公式の手順どおり `--privileged` を付けると、環境のコンテナの中で root になれた場合に方式 1 と同じ危険がある(uid 1000 から root への昇格を防げるかに依存) |
| Linux サーバー | 動く(`--privileged` 付きは公式の手順)。なしは未確認 |
| Mac の OrbStack | 公式記述なし。OrbStack の issue #2478(open)に、非特権 user namespace の可否が Linux マシンごとに食い違うという報告がある。Docker コンテナの中での状況は未確認 |
| データを残せるか | 公式 Dockerfile が `VOLUME /home/rootless/.local/share/docker` を宣言。ここに名前付きボリュームを付ける。所有者が uid 1000 である必要がある(導出) |
| 公開ポート | 入れ子のコンテナの IP は「namespaced inside RootlessKit's network namespace」。`-p` で公開したポートは rootlesskit のポートドライバー(builtin 推奨)が親の名前空間、つまり環境のコンテナに転送する(導出)。1024 未満は追加設定が要る。送信元 IP は既定では伝わらない |
| 最近の変化 | 29.5.0(2026-05-14)で rootless の既定ネットワークドライバーが gvisor-tap-vsock になり、Docker のパッケージは slirp4netns を入れなくなった。公式イメージ dind-rootless は今も slirp4netns と fuse-overlayfs を入れている。rootlesskit の文書では gvisor-tap-vsock は「experimental」 |
| 保守・最新版 | docker:29.10.1-dind-rootless、rootlesskit v3.3.0(2026-10-14) |
| 出典 | https://github.com/docker-library/docs/blob/master/docker/variant-rootless.md 、https://docs.docker.com/engine/security/rootless/ 、https://docs.docker.com/engine/security/rootless/tips/ 、https://docs.docker.com/engine/security/rootless/troubleshoot/ 、https://github.com/docker-library/docker/blob/master/29/dind-rootless/Dockerfile 、https://github.com/moby/buildkit/blob/master/docs/rootless.md 、https://github.com/rootless-containers/rootlesskit/blob/master/docs/network.md |

## 3. Sysbox ランタイム

| 項目 | 内容 |
|---|---|
| 最新版と公開日 | v0.7.2(2026-11-23)。その前は v0.7.1(2026-07-31)、v0.7.0(2026-06-02)、v0.6.7(2025-05-09) |
| 保守状況 | リポジトリは 2026-11-23 に更新、アーカイブされていない。README: 「Docker is the main sponsor of the Sysbox project.」「Sysbox is a community open-source project and it's not officially supported by Docker」「Support is currently offered on a best-effort basis.」。Sysbox Enterprise は単体販売を終え Docker Desktop に組み込まれた。open の issue は 224 件 |
| ライセンス | Apache License 2.0 |
| 必要な権限・設定 | ホストに Sysbox のパッケージを導入(root で動く常駐サービス sysbox-mgr と sysbox-fs)。ホストの init は systemd が必須。Docker の daemon.json にランタイムを登録し、通常は Docker を再起動する(再起動なしの手順も文書にある)。導入時は既存コンテナの停止・削除が推奨。環境のコンテナは `--runtime=sysbox-runc` で起動し、`--privileged` は不要 |
| 対応ディストリビューション・カーネル | 公式パッケージ(.deb、amd64 と arm64)があるのは Ubuntu 18.04〜24.04、Debian 10・11、Flatcar。Ubuntu 24.04 はカーネル 6.8 以降。Fedora、Rocky、Alma、CentOS Stream、Amazon Linux はパッケージが「WIP」でソースからのビルド。RHEL は Enterprise 版のみと記載。カーネル 5.12 未満は shiftfs が必須、6.3 以降は不要。対応表に Debian 12・13 の行があるかは未確認(要約経由で読んだため原文確認が必要) |
| Docker Engine 29 への対応 | 公式の対応表明は見つからなかった(未確認)。v0.7.1 のリリースノートに「Ubuntu 24.04 with kernel 6.8+ under containerd 2.x」への対応がある。issue #1021(open、2026-07-16)は、外側 Docker 29.6.1・Sysbox 0.7.0 で動いているが、中の Docker 29 が containerd snapshotter を使うと、環境のコンテナを削除して作り直した後に中のイメージとコンテナが壊れるという報告。報告者は中の Docker を `"storage-driver": "overlay2"` に固定して回避。メンテナーの回答は確認できず、v0.7.2 のリリースノートにこの修正の記載はない |
| セキュリティ上の性質 | 全コンテナに user namespace を強制。「root user in the container has zero privileges on the host」。procfs と sysfs の一部を仮想化。一方、Community 版は「uses a common user-ID mapping for all system containers」で、コンテナ同士の分離は「is not as strong as it could be」(コンテナごとに別の ID 範囲を割り当てるのは Enterprise 版)。README: 「it does not (yet) provide the same level of isolation as VM-based alternatives」。AppArmor プロファイルは無視され、SELinux 有効のホストは未対応。許可するシステムコールは 300 超で減らせない。v0.7.2 は読み取り専用マウントを書き込み可能にできる問題や、ホストのファイルを読み書き・削除できる問題の修正を含む(GHSA-2m3j-rq9r-wgjr、GHSA-j5mr-7rj2-7p5x、GHSA-x9jv-fw95-9w3q ほか) |
| 既知の制約 | Sysbox のコンテナでは `--privileged`、`--userns=host`、`--pid=host`、`--net=host` が使えない。mknod、入れ子の user namespace、ホストデバイスへのアクセスに制限。チェックポイント未対応。Sysbox の入れ子は不可。中の Docker は data-root が既定の `/var/lib/docker` でなければならず、中で userns-remap は使えない。`docker cp` が失敗する不具合(#1017、open、shiftfs を使わない構成で発生)。入れ子の user namespace からの procfs マウント失敗(#1062、open)。sysbox-fs が固まる報告(#1018、#1047、open) |
| Linux サーバー | 対応ディストリビューションなら動く。本番サーバーのディストリビューションとカーネルの照合が要る |
| Mac の OrbStack・Docker Desktop | OrbStack の公式ドキュメント、リリースノート、issue を「sysbox」で検索して該当なし(未確認)。Sysbox の README に macOS の記述なし。Docker Desktop では Sysbox を Enhanced Container Isolation として利用する形(方式 7) |
| データを残せるか | 既定では、実行中に取得したイメージは環境のコンテナを削除すると消える。ホストのディレクトリまたは Docker ボリュームを `/var/lib/docker` に付ければ残る。同じボリュームを同時に付けられるのは 1 つのコンテナだけ(違反は作成時にエラー)。上の issue #1021 の制約に注意 |
| 公開ポート | 中の dockerd は環境のコンテナのネットワーク名前空間で動くので、環境のコンテナ自身のポートに現れる(導出。公式の dind 文書にポート公開の記述はない) |
| 出典 | https://github.com/nestybox/sysbox 、https://github.com/nestybox/sysbox/releases 、docs/distro-compat.md、docs/user-guide/install-package.md、docs/user-guide/dind.md、docs/user-guide/security.md、docs/user-guide/limitations.md(いずれも同リポジトリ)、https://github.com/nestybox/sysbox/issues/1021 |

## 4. 環境ごとに dockerd のサイドカー・コンテナを置く

| 項目 | 内容 |
|---|---|
| 必要な権限・設定 | サイドカー(docker:dind)に `--privileged`。環境のコンテナは非特権のまま `DOCKER_HOST` でつなぐ。公式 README は共有ネットワーク上の別名 `docker` と TLS 証明書のボリューム共有(`DOCKER_TLS_CERTDIR`)でつなぐ例を載せている |
| セキュリティ上の性質 | 環境のコンテナは非特権だが、サイドカーの Docker API を全面的に操作できる。Docker 公式の「all or nothing」(API に届く者は何でもできる)が当たるので、サイドカーに `--privileged` の入れ子コンテナやサイドカーのファイルシステムをマウントしたコンテナを作らせれば、privileged なサイドカーの権限に届く(導出)。到達点は方式 1 と同じホスト |
| Linux・Mac | 方式 1 と同じ |
| データを残せるか | サイドカーの `/var/lib/docker` に名前付きボリューム(方式 1 と同じ)。環境のコンテナのファイルを入れ子のコンテナへ bind マウントするには、同じパスをサイドカーにも見せる必要がある(導出) |
| 公開ポート | ネットワーク名前空間を共有しない場合、公開ポートはサイドカーのコンテナの IP に現れ、環境のコンテナ自身のポートにはならない(導出)。`--network container:<環境>` で共有すれば環境のコンテナのポートになるはずだが、この組み合わせを説明した公式ページは今回開いておらず未確認 |
| 上限 | サイドカーに付けた上限が入れ子全体に効く(導出)。環境のコンテナとは別枠になる |
| 出典 | https://github.com/docker-library/docs/blob/master/docker/content.md 、https://docs.docker.com/engine/extend/plugins_authorization/ |

## 5. ホストの Docker ソケットを認可プロキシ越しに渡す

| 項目 | Tecnativa/docker-socket-proxy | wollomatic/socket-proxy |
|---|---|---|
| 最新版 | v0.6.0(2026-11-17)、Apache-2.0 | 1.14.0(2026-11-21)、ライセンスは GitHub の自動判定で不明(未確認) |
| 仕組み | HAProxy。環境変数で API の区分(CONTAINERS、IMAGES、POST など)ごとに許可・拒否。既定で許可は EVENTS、PING、VERSION のみ | HTTP メソッドごとの正規表現の許可リスト。既定は全拒否 |
| 他人のコンテナを見えなくできるか | 所有者やラベルで絞る機能、リクエスト本文の検査の記述なし | 見える範囲をコンテナ単位で絞る専用機能の記述なし。プロキシを使うコンテナごとに許可リストをラベルで変える機能はある |
| bind マウントを禁じられるか | 記述なし | `-allowbindmountfrom` で bind 元を指定ディレクトリに限定できる。ただし公式が「This option is a request filter, not a sandbox for otherwise untrusted Docker API clients.」と明記し、privileged、ホスト名前空間、capabilities、デバイスは制限しない |
| 公式の注意 | 「Never expose this container's port to a public network.」POST などは「Maximum caution when enabling these.」 | 「Never expose socket-proxy to a public network. It is meant to be used in a secure environment only.」 |

共通事項:
- `docker compose up` にはコンテナ・ネットワーク・ボリュームの作成(POST)が要る。作成を許すと、API の区分単位の制御では privileged コンテナやホストパスのマウントを止められない(導出)。
- 入れ子ではなくホストの Docker に兄弟コンテナができる。公開ポートはホストのポートになり、環境のコンテナ自身のポートにはならない。利用者間でコンテナ名・ポート・ネットワークがぶつかる。イメージとボリュームは全利用者で共有になる(導出)。
- Docker 公式の認可プラグインは、TLS クライアント証明書の利用者名とリクエスト本文を見て可否を決められる。ただし「Docker's out-of-the-box authorization model is all or nothing」で、利用者ごとの分離は自作のプラグインが要る。gRPC(`POST /grpc`)は検査されず、JSON 以外の本文は見えない。
- Linux・Mac とも動作自体はソケットがあれば可能。
- 出典: https://github.com/Tecnativa/docker-socket-proxy 、https://github.com/wollomatic/socket-proxy 、https://docs.docker.com/engine/extend/plugins_authorization/

## 6. rootless Podman を環境の中で動かす

| 項目 | 内容 |
|---|---|
| 最新版 | Podman v6.2.1(2026-11-24)、Apache-2.0。podman-compose v1.6.0(2026-06-03)、GPL-2.0 |
| 公式イメージ | quay.io/podman/stable(Fedora ベース)。uid 1000 の `podman` ユーザーと subuid(`podman:1:999`、`podman:1001:64535`)を設定済み。fuse-overlayfs を同梱。Containerfile のコメント: 「This image can be used to create a container that runs safely with the default set of privileges granted to the container.」 |
| `--privileged` なしの条件 | Red Hat の記事(Podman の開発者 Dan Walsh)によると、外側が Podman の場合、中を rootless で動かす例は `--user podman --security-opt label=disable --device /dev/fuse`(外側が rootful のときは `--security-opt unmask=ALL` を追加)。中を rootful で動かすなら `--cap-add=sys_admin,mknod` が要るが、rootless ならこの 2 つは不要と書かれている。外側が Docker の場合は Docker の既定 seccomp のほうが厳しいので、`seccomp=unconfined` か Podman のプロファイル(`/usr/share/containers/seccomp.json`)の指定が要る。外側が Docker で中が rootless の場合の正確なフラグ一式は原文で未確認。記事は Podman 6 より前のもの。公式 README の例は `--privileged` 付き |
| セキュリティ上の性質 | 記事: 中の rootless Podman は強く制限され、抜け出すのは難しい。`--privileged` は推奨しない立場。seccomp や SELinux ラベルの解除は必要になる。常駐デーモンがない(API が要るときだけ `podman system service` を動かす) |
| compose | `podman compose` は「a thin wrapper around an external compose provider such as docker-compose or podman-compose」。両方あれば docker-compose を優先。Podman のソケットに向けて実行する。Docker の compose との互換範囲の詳細は未確認 |
| Linux サーバー | 動く見込み(記事の手順)。Docker Engine 29 の上での動作は未確認 |
| Mac の OrbStack | OrbStack の issue #2025(open、2025-06-30〜2026-01)に、Linux マシンの中の入れ子 Podman が subuid や pasta のエラーで失敗する報告がある。Docker コンテナの中での状況は未確認。issue #88「Podman support」も open |
| データを残せるか | rootless の保存先は `/home/podman/.local/share/containers`。記事は Docker のボリュームが root 所有になる点に触れており、uid 1000 が書けるボリュームが要る。fuse-overlayfs は任意のファイルシステムに置ける |
| 公開ポート | rootless のネットワーク(pasta など)が環境のコンテナのネットワーク名前空間へ転送する想定(導出、未確認) |
| 上限 | 入れ子のコンテナごとの上限は cgroup v2 の委譲が要る(未確認)。環境のコンテナ全体への上限は効く(導出) |
| 出典 | https://github.com/containers/image_build/blob/main/podman/README.md 、同 Containerfile、https://www.redhat.com/en/blog/podman-inside-container 、https://docs.podman.io/en/latest/markdown/podman-compose.1.html 、https://github.com/orbstack/orbstack/issues/2025 |

## 7. そのほかの方式

| 方式 | 確かめた事実 | Linux サーバー | Mac | 出典 |
|---|---|---|---|---|
| Docker Desktop の Enhanced Container Isolation | Sysbox を使って実装。「Docker-in-Docker and Kubernetes-in-Docker still work with ECI but run much more securely.」。Docker Business の契約が必須。Docker Desktop の機能として説明され、Docker Engine 単体での利用は記述なし。拡張機能のコンテナは保護対象外 | Docker Engine では使えない見込み(明記はなく未確認) | Docker Desktop では可。OrbStack では不可(別製品) | https://docs.docker.com/enterprise/security/hardened-desktop/enhanced-container-isolation/ ほか enable-eci、limitations |
| gVisor(runsc)の中の Docker | 公式チュートリアルあり。ホストに runsc を導入し、`--net-raw`(Docker 28 以降は `--allow-packet-socket-write` も)を設定。環境のコンテナは `--cap-add all --security-opt seccomp=unconfined` だが「gVisor never runs with capabilities on the host Linux kernel」。Docker 29 以降は `/var/lib/docker` に tmpfs を置く(推奨)か containerd snapshotter を切る必要がある。中の dockerd は `--iptables=false` で動かし、ポート公開が効かないので `--network=host` を使うとされる。tmpfs だとデータは残らない | 可(導入が要る) | 未確認 | https://gvisor.dev/docs/tutorials/docker-in-gvisor/ (gVisor 最新リリース 2026-11-26) |
| Kata Containers の中の Docker | 公式文書は Kubernetes の Pod 例(`privileged: true`)。「Docker can no longer be used to create containers using a Kata Containers runtime」とあり、containerd 経由が前提。virtio-fs は overlay の上位層にできず、メモリ上のボリュームかループバックのディスクが要る。この記述が現在の Docker Engine にも当たるかは未確認 | 仮想化対応のホストと containerd が要る | 入れ子の仮想化が要る。未確認 | https://github.com/kata-containers/kata-containers/blob/main/docs/how-to/how-to-run-docker-with-kata.md (Kata 4.4.0、2026-11-17) |
| ホストの Docker の userns-remap | コンテナの root をホストの非特権 uid に対応づける。設定はデーモン全体で 1 つ。`--privileged` は `--userns=host` を併用しないと使えず、`--pid=host` と `--network=host` も不可。有効にすると既存のイメージとコンテナが見えなくなる。Docker 29 の containerd image store 既定化の対象外。privileged の dind と組み合わせると、その環境は user namespace の保護から外れる(導出) | 可 | OrbStack の daemon.json で設定できるかは未確認 | https://docs.docker.com/engine/security/userns-remap/ |
| Docker Sandboxes(`sbx`) | コーディングエージェント向け。サンドボックスごとに VM と専用の Docker デーモンを持つ(「Full (hypervisor)」)。`sbx` とローカルの計算資源は商用でも無料、組織の一元管理は有料。Docker の 2026 年 1 月のブログは microVM を macOS と Windows 向けとし、Linux は今後の項目としていた。現在の Linux 対応と、共有サーバーでの複数利用者運用は未確認 | 未確認 | 可(公式ブログ)。OrbStack とは別製品 | https://docs.docker.com/ai/sandboxes/ 、https://docs.docker.com/ai/sandboxes/architecture/ 、https://www.docker.com/blog/why-microvms-the-architecture-behind-docker-sandboxes/ |

## 選定で注意すべき事実

- Docker の公式文書は、通常の dind と rootless の dind のどちらにも `--privileged` が必要と書いている。rootless の dockerd を `--privileged` なしでコンテナの中で動かす公式の手順は見つからなかった。
- `--privileged` について公式は「Containers in this mode can get a root shell on the host and take control over the system」と書いている。エージェントが確認なしでコマンドを実行する前提では、uid 1000 から root になれる経路(sudo など)の有無が rootless 方式の安全性を左右する。
- サイドカー方式は環境のコンテナ自体を非特権にできるが、環境からサイドカーの Docker API を全面的に操作できるので、privileged なサイドカーの権限に届く。
- ソケットプロキシは 2 製品とも、利用者ごとに見える範囲を分ける機能を持たない。wollomatic は bind マウント制限を「not a sandbox for otherwise untrusted Docker API clients」と明記している。この方式では公開ポートがホスト側に現れる。
- Sysbox は `--privileged` なしで入れ子の Docker を動かせる唯一の Docker Engine 向けランタイムとして確認できたが、Docker 社の公式サポート対象ではなく「best-effort」である。Community 版は全コンテナが同じ uid 対応づけを共有する。
- Sysbox v0.7.2(2026-11-23)は、コンテナからホストのファイルに触れられる脆弱性の修正を複数含む。それ以前の版を使う選択肢はこの点の確認が要る。
- Sysbox の公式パッケージは Ubuntu と Debian 向けの .deb のみで、RHEL 系はソースからのビルドになる。ホストは systemd が必須で、導入時に Docker の再起動か代替手順が要る。
- Sysbox と Docker 29 の組み合わせで、中の Docker が既定の containerd image store を使うと、環境のコンテナを作り直したときに中のデータが壊れる issue(#1021)が open のまま。報告者の回避策は中の Docker を overlay2 に固定すること。
- Sysbox では、中のデータ用ボリュームを同時に付けられるコンテナは 1 つだけで、中の data-root は `/var/lib/docker` 固定。
- Sysbox が Mac の OrbStack で使えるかの記述は、OrbStack 側にも Sysbox 側にも見つからなかった。開発(Mac)と本番(Linux)で同じ方式を使えるかは実機確認が要る。
- OrbStack の公式ドキュメントは入れ子の Docker・rootless・user namespace に触れていない。issue には、非特権 user namespace の可否が Linux マシンごとに食い違う報告(#2478、open)と、入れ子の Podman が失敗する報告(#2025、open)がある。
- Docker 29 の新規インストールは containerd image store が既定。入れ子のデータの保存先、overlay を重ねられない制約、Sysbox の issue、gVisor の手順のすべてがこの変更の影響を受ける。
- 入れ子のデータを残すには、dind は `/var/lib/docker`、dind-rootless は `/home/rootless/.local/share/docker`、Podman は `/home/podman/.local/share/containers` に名前付きボリュームを付ける。uid 1000 で動く方式はボリュームの所有者を合わせる必要がある。
- 入れ子のコンテナごとの上限(`docker run --memory` など)は、rootless では cgroup v2 と systemd がそろったときだけ効く。環境のコンテナ全体への上限は、どの入れ子方式でも外側の Docker が付けたものが合計に効く(カーネルの仕様からの導出で、実機では未確認)。
- 公開ポートが環境のコンテナ自身のポートになるのは、dockerd(または Podman)が環境のコンテナのネットワーク名前空間で動く方式(1、2、3、6)。サイドカーはサイドカーのポート、ソケットプロキシはホストのポートになる。いずれも導出で、実機では未確認。
- 「環境から、ほかの利用者の環境に通信できない」という要件は、どの方式でも外側の Docker ネットワークの分け方で決まり、今回調べた入れ子の方式そのものは解決しない(導出)。
- Enhanced Container Isolation は Docker Desktop と Docker Business 契約が前提で、Linux サーバーの Docker Engine には当てはまらない見込み。
- gVisor の中の Docker は、公式手順ではデータを tmpfs に置き、ポート公開が効かない。データを残す要件とポートの要件の両方に関わる。

## 未確認のまま残った主な項目

- rootless の dockerd を `--privileged` なしで動かすための正確なフラグ一式と、Docker 29 での可否
- Sysbox の Docker Engine 29 への公式な対応表明、対応表の Debian 12・13 の扱い、OrbStack での可否
- OrbStack の Docker コンテナの中で非特権 user namespace、`/dev/fuse`、`/dev/net/tun` が使えるか
- 外側が Docker Engine で中が rootless Podman の場合の必要フラグ(原文での確認)、Podman と docker compose の互換範囲
- Docker Sandboxes の Linux 対応と複数利用者での運用
- wollomatic/socket-proxy のライセンス
- `--network container:` でサイドカーと環境のネットワーク名前空間を共有したときの挙動
