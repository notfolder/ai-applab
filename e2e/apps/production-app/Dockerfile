# Web も DB と同じ PostgreSQL のイメージを使い、入っている道具（sh、busybox の nc、psql）だけで動かす
FROM postgres:16-alpine
COPY web.sh /app/web.sh
# 待ち受けのプロセス（nc）をシェルの子として動かし、止めるとコンテナも止まるようにする（監視のシナリオで止める）。
# 停止の合図（SIGTERM）ですぐ終わるようにする（受けないと docker が 10 秒待ってから強制終了し、再起動が遅くなる）
CMD ["sh", "-c", "trap 'exit 0' TERM; sh /app/web.sh & wait $!; exit 0"]
