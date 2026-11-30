#!/bin/bash
# 本番環境の起動スクリプト。コンテナの起動のたびに、受信の制限、入れ子の Docker の起動、今の版の起動を順に行う。
set -u

STATUS_DIR=/run/applab
RELAY_SOCKET=/run/applab-relay/docker.sock
APP_DIR=/srv/applab/app/current
ENV_FILE=/srv/applab/env/.env
mkdir -p "$STATUS_DIR" /run/applab-relay

# --- 1. 本番環境専用のネットワークの外と、そのゲートウェイのアドレスからの新しい接続を受け付けない ---
# Docker ネットワークどうしの通信を止めない実行環境（Mac の OrbStack など）でも、
# 環境やほかの本番環境から、この本番環境に直接は届かないようにする。
restrict_inbound() {
  [ -n "${APPLAB_ENV_SUBNET:-}" ] || return 0
  local gateway
  gateway="$(python3 -c '
import socket, struct
for line in open("/proc/net/route"):
    fields = line.split()
    if fields[0] != "Iface" and fields[1] == "00000000":
        print(socket.inet_ntoa(struct.pack("<L", int(fields[2], 16))))
        break
')"
  iptables -t mangle -F PREROUTING
  if [ -n "$gateway" ]; then
    iptables -t mangle -A PREROUTING -i eth0 -m conntrack --ctstate NEW -s "$gateway" -j DROP
  fi
  iptables -t mangle -A PREROUTING -i eth0 -m conntrack --ctstate NEW ! -s "$APPLAB_ENV_SUBNET" -j DROP
}

# --- 2. 入れ子の Docker。既定の unix ソケットと中継用の unix ソケットの 2 つだけで待ち受ける ---
# 30 秒以内に使えるようになったかを結果のファイルに書く（失敗しても先へ進む）
DOCKERD_PID=""
start_nested_docker() {
  rm -f /var/run/docker.pid /var/run/docker.sock "$RELAY_SOCKET" /run/docker/containerd/containerd.pid
  # cgroup v2 では、入れ子のコンテナ用の制御を子に渡すために、いま動いているプロセスを別の枠へ移す
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    mkdir -p /sys/fs/cgroup/init
    xargs -rn1 < /sys/fs/cgroup/cgroup.procs > /sys/fs/cgroup/init/cgroup.procs 2>/dev/null || true
    sed -e 's/ / +/g' -e 's/^/+/' < /sys/fs/cgroup/cgroup.controllers > /sys/fs/cgroup/cgroup.subtree_control 2>/dev/null || true
  fi
  dockerd -H unix:///var/run/docker.sock -H "unix://$RELAY_SOCKET" > /var/log/dockerd.log 2>&1 &
  DOCKERD_PID=$!
  local result=failed
  for _ in $(seq 1 30); do
    if docker info > /dev/null 2>&1; then
      result=ok
      break
    fi
    if ! kill -0 "$DOCKERD_PID" 2>/dev/null; then
      break
    fi
    sleep 1
  done
  echo "$result" > "$STATUS_DIR/docker-status"
  [ "$result" = ok ]
}

# --- 3. 今の版があれば docker compose で起動する（失敗しても先へ進む。基盤は待たない） ---
start_current_version() {
  local found=""
  for name in compose.yaml compose.yml docker-compose.yaml docker-compose.yml; do
    if [ -f "$APP_DIR/$name" ]; then
      found="$name"
      break
    fi
  done
  [ -n "$found" ] || return 0
  [ -f "$ENV_FILE" ] || : > "$ENV_FILE" 2>/dev/null || true
  docker compose -p app --project-directory "$APP_DIR" --env-file "$ENV_FILE" up -d \
    > /var/log/applab-compose-up.log 2>&1 || echo "今の版を起動できませんでした" >&2
}

restrict_inbound || echo "受信の制限を設定できませんでした" >&2
if start_nested_docker; then
  start_current_version &
fi

shutdown() {
  if [ -n "$DOCKERD_PID" ]; then
    kill -TERM "$DOCKERD_PID" 2>/dev/null
  fi
  wait
  exit 0
}
trap shutdown TERM INT

# 入れ子の Docker の終わりを待つ。起動できなかったときも、警告を読めるようにコンテナは動かしておく
if [ -n "$DOCKERD_PID" ] && kill -0 "$DOCKERD_PID" 2>/dev/null; then
  wait "$DOCKERD_PID"
else
  sleep infinity &
  wait $!
fi
