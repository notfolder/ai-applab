#!/bin/sh
# SMB サーバーを起動する。利用者と共有は、基盤がこのコンテナの中で Samba の標準のコマンドを実行して足す。
set -eu
mkdir -p /var/lib/samba/private /var/log/samba /run/samba
exec smbd --foreground --no-process-group --debug-stdout
