# Web も DB と同じ PostgreSQL のイメージを使い、入っている道具（sh、busybox の nc、psql）だけで動かす
FROM postgres:16-alpine
COPY web.sh /app/web.sh
# 待ち受けのプロセス（nc）をシェルの子として動かし、止めるとコンテナも止まるようにする（監視のシナリオで止める）
CMD ["sh", "-c", "sh /app/web.sh; exit 0"]
