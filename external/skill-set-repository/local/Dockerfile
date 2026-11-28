# この Mac の中に置く、E2E の real モード用のセットのリポジトリ。
# 模擬ではなく、git 標準の配信機能（git http-backend）で本物のリポジトリを HTTP で配信する。
FROM alpine:3.22
RUN apk add --no-cache git git-daemon lighttpd \
    && git config --system --add safe.directory "*"
COPY lighttpd.conf /etc/lighttpd/lighttpd.conf
COPY entrypoint.sh /usr/local/bin/set-repo-entrypoint
RUN chmod 0755 /usr/local/bin/set-repo-entrypoint
EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/set-repo-entrypoint"]
