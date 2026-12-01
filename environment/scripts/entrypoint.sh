#!/bin/bash
# 環境の起動スクリプト。コンテナの起動のたびに、Git の設定、入れ子の Docker の起動、
# 本番の調査の中継を指す Docker のコンテキスト prod の用意、claudecodeui の起動を順に行う。
set -u

NODE_HOME=/home/node
STATUS_DIR=/run/applab
mkdir -p "$STATUS_DIR"

as_node() {
  runuser -u node -- env HOME="$NODE_HOME" "$@"
}

urlencode() {
  printf '%s' "$1" | jq -sRr @uri
}

# --- 1. Git の名前とメールアドレス、Git の道具と git の認証 ---
configure_git() {
  if [ -n "${GIT_USER_NAME:-}" ]; then
    as_node git config --global user.name "$GIT_USER_NAME"
  fi
  if [ -n "${GIT_USER_EMAIL:-}" ]; then
    as_node git config --global user.email "$GIT_USER_EMAIL"
  fi

  # 前の起動で書いた認証を消す（アクセストークンが無くなったときに残さないため）
  rm -f "$NODE_HOME/.git-credentials" "$NODE_HOME/.config/gh/hosts.yml" "$NODE_HOME/.config/glab-cli/config.yml"
  as_node git config --global --unset-all credential.helper 2>/dev/null || true
  # 種類、ホスト名、アクセストークンのどれかが無ければ、認証を作らない
  if [ -z "${GIT_KIND:-}" ] || [ -z "${GIT_HOST:-}" ] || [ -z "${GIT_TOKEN:-}" ]; then
    return
  fi

  # 認証は接続設定のホストにだけ、https:// と http:// の両方に書く
  local encoded
  encoded="$(urlencode "$GIT_TOKEN")"
  as_node git config --global credential.helper store
  printf 'https://oauth2:%s@%s\nhttp://oauth2:%s@%s\n' "$encoded" "$GIT_HOST" "$encoded" "$GIT_HOST" \
    > "$NODE_HOME/.git-credentials"
  chown node:node "$NODE_HOME/.git-credentials"
  chmod 600 "$NODE_HOME/.git-credentials"

  if [ "$GIT_KIND" = "github" ]; then
    as_node mkdir -p "$NODE_HOME/.config/gh"
    jq -n --arg host "$GIT_HOST" --arg token "$GIT_TOKEN" \
      '{($host): {oauth_token: $token, git_protocol: "https"}}' > "$NODE_HOME/.config/gh/hosts.yml"
    chown node:node "$NODE_HOME/.config/gh/hosts.yml"
    chmod 600 "$NODE_HOME/.config/gh/hosts.yml"
  elif [ "$GIT_KIND" = "gitlab" ]; then
    as_node mkdir -p "$NODE_HOME/.config/glab-cli"
    jq -n --arg host "$GIT_HOST" --arg token "$GIT_TOKEN" \
      '{host: $host, git_protocol: "https", hosts: {($host): {token: $token, api_protocol: "https", git_protocol: "https"}}}' \
      > "$NODE_HOME/.config/glab-cli/config.yml"
    chown node:node "$NODE_HOME/.config/glab-cli/config.yml"
    chmod 600 "$NODE_HOME/.config/glab-cli/config.yml"
  fi
}

# --- 2. 入れ子の Docker。30 秒以内に使えるようになったかを結果のファイルに書く（失敗しても先へ進む） ---
DOCKERD_PID=""
start_nested_docker() {
  rm -f /var/run/docker.pid /var/run/docker.sock /run/docker/containerd/containerd.pid
  # cgroup v2 では、入れ子のコンテナ用の制御を子に渡すために、いま動いているプロセスを別の枠へ移す
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    mkdir -p /sys/fs/cgroup/init
    xargs -rn1 < /sys/fs/cgroup/cgroup.procs > /sys/fs/cgroup/init/cgroup.procs 2>/dev/null || true
    sed -e 's/ / +/g' -e 's/^/+/' < /sys/fs/cgroup/cgroup.controllers > /sys/fs/cgroup/cgroup.subtree_control 2>/dev/null || true
  fi
  dockerd > /var/log/dockerd.log 2>&1 &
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
}

# --- 2-2. 本番の調査の中継を指す Docker のコンテキスト prod（失敗しても先へ進む） ---
# Docker の CLI の設定の HttpHeaders に環境の合言葉を書き（ほかの項目は残す）、
# コンテキスト prod を中継の URL で作るか直す。既定のコンテキストは変えない。
configure_production_context() {
  [ -n "${APPLAB_RELAY_URL:-}" ] && [ -n "${APPLAB_ENV_TOKEN:-}" ] || return 0
  local dir="$NODE_HOME/.docker"
  local file="$dir/config.json"
  as_node mkdir -p "$dir" || return 1
  local current='{}'
  if [ -s "$file" ] && jq -e 'type == "object"' "$file" > /dev/null 2>&1; then
    current="$(cat "$file")"
  fi
  printf '%s' "$current" | jq --arg token "$APPLAB_ENV_TOKEN" \
    '.HttpHeaders = ((if (.HttpHeaders | type) == "object" then .HttpHeaders else {} end) + {"X-Applab-Env-Token": $token})' \
    > "$file.tmp" || return 1
  mv "$file.tmp" "$file"
  chown node:node "$file"
  chmod 600 "$file"
  if as_node docker context inspect prod > /dev/null 2>&1; then
    as_node docker context update prod --docker "host=$APPLAB_RELAY_URL" > /dev/null
  else
    as_node docker context create prod --docker "host=$APPLAB_RELAY_URL" > /dev/null
  fi
}

# --- 0. 環境専用のネットワークの外からの新しい接続を受け付けない ---
# Docker ネットワークどうしの通信を止めない実行環境（Mac の OrbStack など）でも、
# ほかの利用者の環境から、この環境と公開アプリに直接は届かないようにする。
# 入れ子の Docker が公開したポートへの転送にも効くよう、受け取った直後の段で判定する。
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

restrict_inbound || echo "受信の制限を設定できませんでした" >&2
configure_git
start_nested_docker
configure_production_context || echo "Docker のコンテキスト prod を用意できませんでした" >&2

# --- 3. 作業フォルダに移り、環境の利用者で claudecodeui をポート 3001 で起動する ---
# 開けるフォルダは /workspace の下（作業フォルダと worktree のフォルダ）に限る
cd "${APPLAB_APP_DIR:-/workspace}" 2>/dev/null || cd /workspace
as_node env WORKSPACES_ROOT=/workspace cloudcli start --port 3001 &
CLOUDCLI_PID=$!

shutdown() {
  kill -TERM "$CLOUDCLI_PID" 2>/dev/null
  if [ -n "$DOCKERD_PID" ]; then
    kill -TERM "$DOCKERD_PID" 2>/dev/null
  fi
  wait
  exit 0
}
trap shutdown TERM INT

wait "$CLOUDCLI_PID"
