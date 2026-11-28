# リバースプロキシ: 公式イメージに、設定ファイルを生成する起動スクリプトを足す
FROM caddy:2.11.9
COPY entrypoint.sh /usr/local/bin/applab-caddy-entrypoint
RUN chmod 0755 /usr/local/bin/applab-caddy-entrypoint
ENTRYPOINT ["/usr/local/bin/applab-caddy-entrypoint"]
