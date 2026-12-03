#!/bin/sh
# テスト用のアプリの Web。PostgreSQL のイメージに入っている道具（sh、busybox の nc、psql）だけで動く。
# 引数なし: WEB_PORT で待ち受け、接続ごとにこのスクリプトを handle の引数で動かす。
# handle: 要求の 1 行目を読み、GET / なら版の文字列と DB の一覧を、GET /add?item=名前 なら DB に 1 件書いてから
# 同じ HTML を返す。DB に届かなければ 503 を返す。
VERSION="version-1"

psql_run() {
    PGPASSWORD="$DB_PASSWORD" psql -h db -U postgres -At -v ON_ERROR_STOP=1 -c "$1" 2>/dev/null
}

respond() {
    # $1: 状態の行の後半、$2: 本文
    printf 'HTTP/1.0 %s\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: %s\r\nConnection: close\r\n\r\n%s' \
        "$1" "$(printf '%s' "$2" | wc -c | tr -d ' ')" "$2"
}

handle() {
    cr=$(printf '\r')
    read -r method target _rest || exit 0
    target=${target%"$cr"}
    # 要求の見出しを読み切る（読み残すと接続を閉じたときに相手へ応答が届かないことがある）
    while read -r line; do
        line=${line%"$cr"}
        [ -z "$line" ] && break
    done
    path=${target%%\?*}
    if ! psql_run "create table if not exists items (name text)" >/dev/null; then
        respond "503 Service Unavailable" "db is not ready"
        exit 0
    fi
    if [ "$path" = "/add" ]; then
        query=""
        case "$target" in *\?*) query=${target#*\?} ;; esac
        item=""
        case "&$query" in *"&item="*) item=${query#*item=}; item=${item%%&*} ;; esac
        item=$(printf '%b' "$(printf '%s' "$item" | sed 's/+/ /g; s/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g')")
        escaped=$(printf '%s' "$item" | sed "s/'/''/g")
        if ! psql_run "insert into items values ('$escaped')" >/dev/null; then
            respond "503 Service Unavailable" "db is not ready"
            exit 0
        fi
    elif [ "$path" != "/" ]; then
        respond "404 Not Found" "not found"
        exit 0
    fi
    if ! items=$(psql_run "select name from items order by name"); then
        respond "503 Service Unavailable" "db is not ready"
        exit 0
    fi
    list=$(printf '%s\n' "$items" | sed '/^$/d; s/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g; s/.*/<li>&<\/li>/' | tr -d '\n')
    respond "200 OK" "<p id='version'>$VERSION</p><ul>$list</ul>"
}

if [ "$1" = "handle" ]; then
    handle
    exit 0
fi
exec nc -lk -p "${WEB_PORT:-8000}" -e /bin/sh /app/web.sh handle
