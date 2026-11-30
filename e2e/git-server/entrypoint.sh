#!/bin/sh
# E2E の Git サーバーを起動する。リポジトリはテストが git init --bare --initial-branch=main で作る。
set -eu
mkdir -p /var/www /srv/git
exec lighttpd -D -f /etc/lighttpd/lighttpd.conf
