# E2E のアプリのリポジトリを置く Git サーバー（mock と real の両方のモードで使う）。
# git 標準の配信機能（git http-backend）を lighttpd の CGI で動かし、Basic 認証でアクセストークンを確かめる。
# リポジトリは /srv/git に置き、コンテナを消すと消える。
FROM alpine:3.22
RUN apk add --no-cache git git-daemon lighttpd lighttpd-mod_auth \
    && git config --system --add safe.directory "*"
COPY lighttpd.conf /etc/lighttpd/lighttpd.conf
COPY git-users /etc/lighttpd/git-users
COPY entrypoint.sh /usr/local/bin/app-git-entrypoint
RUN chmod 0644 /etc/lighttpd/git-users && chmod 0755 /usr/local/bin/app-git-entrypoint
EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/app-git-entrypoint"]
