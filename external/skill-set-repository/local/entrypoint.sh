#!/bin/sh
# この Mac の中のセットのリポジトリを配信する。リポジトリは、セットの作り方の手順（create-skill-set）で空のものを作って push する。
set -eu
mkdir -p /var/www /srv/git
exec lighttpd -D -f /etc/lighttpd/lighttpd.conf
