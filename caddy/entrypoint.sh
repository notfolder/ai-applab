#!/bin/sh
# 環境変数のポートの範囲と証明書の設定から Caddy の設定ファイルを生成して起動する。実行中に設定は変えない。
set -eu

OUT="${CADDYFILE:-/etc/caddy/Caddyfile}"
# 基盤を呼ぶ名前。基盤用のネットワークにしか無い名前にする（基盤は環境ごとの専用ネットワークにも参加するため）
UPSTREAM="${APPLAB_UPSTREAM:-applab-core:8000}"
PUBLIC_PORT="${PUBLIC_PORT:-8080}"
APP_PORT_START="${APP_PORT_START:-20000}"
APP_PORT_END="${APP_PORT_END:-20099}"
ENV_PORT_START="${ENV_PORT_START:-21000}"
ENV_PORT_END="${ENV_PORT_END:-21299}"
CERT="${TLS_CERT_PATH:-/certs/tls.crt}"
KEY="${TLS_KEY_PATH:-/certs/tls.key}"

# 証明書と秘密鍵があれば、すべてのポートを HTTPS で待ち受ける
if [ -s "$CERT" ] && [ -s "$KEY" ]; then
  SITE_PREFIX="https://${PUBLIC_HOST}"
  TLS_LINE="tls $CERT $KEY"
else
  SITE_PREFIX="http://"
  TLS_LINE=""
fi

# 中継の前に、基盤のログインのクッキーと送り先のヘッダーを取り除く
STRIP='header_up -X-Applab-Upstream
			header_up Cookie "applab_session=[^;]*;? ?" ""'

{
cat <<EOF
{
	admin off
	auto_https off
}

# 基盤の画面用のポート。/gate と /internal は利用者のブラウザからは届かない
${SITE_PREFIX}:${PUBLIC_PORT} {
	${TLS_LINE}
	@blocked path /gate /gate/* /internal /internal/*
	respond @blocked 404
	reverse_proxy ${UPSTREAM}
}
EOF

# 公開アプリ用のポート。基盤の判定のあと、基盤が返した送り先へ中継する
port="$APP_PORT_START"
while [ "$port" -le "$APP_PORT_END" ]; do
cat <<EOF

${SITE_PREFIX}:${port} {
	${TLS_LINE}
	route {
		forward_auth ${UPSTREAM} {
			uri /gate/app
			header_up X-Applab-Port ${port}
			copy_headers X-Applab-Upstream X-Platform-Identity
		}
		reverse_proxy {http.request.header.X-Applab-Upstream} {
			${STRIP}
		}
	}
	handle_errors {
		header Content-Type "text/plain; charset=utf-8"
		respond "アプリは現在動いていません" 503
	}
}
EOF
port=$((port + 1))
done

# 環境の画面用のポート。基盤の判定のあと、入るためのページは基盤へ、
# 先頭のページで「入った」クッキーが無い通信は入るためのページへ移し、ほかは環境へ中継する
port="$ENV_PORT_START"
while [ "$port" -le "$ENV_PORT_END" ]; do
cat <<EOF

${SITE_PREFIX}:${port} {
	${TLS_LINE}
	route {
		forward_auth ${UPSTREAM} {
			uri /gate/env
			header_up X-Applab-Port ${port}
			copy_headers X-Applab-Upstream
		}
		@enter path /__applab_enter
		handle @enter {
			rewrite * /gate/env-enter
			reverse_proxy ${UPSTREAM} {
				header_up X-Applab-Port ${port}
				header_up -X-Applab-Upstream
			}
		}
		@needenter {
			method GET
			path /
			not header_regexp Cookie "applab_entered_${port}=1"
		}
		redir @needenter /__applab_enter 302
		reverse_proxy {http.request.header.X-Applab-Upstream} {
			${STRIP}
		}
	}
	handle_errors {
		header Content-Type "text/plain; charset=utf-8"
		respond "環境は現在動いていません" 503
	}
}
EOF
port=$((port + 1))
done
} > "$OUT"

if [ "${1:-}" = "validate" ]; then
  exec caddy validate --config "$OUT" --adapter caddyfile
fi
exec caddy run --config "$OUT" --adapter caddyfile
