# psql を使うため PostgreSQL のイメージに Python を足す
FROM postgres:16-alpine
RUN apk add --no-cache python3
COPY server.py /app/server.py
# Web のプロセスを止めるとコンテナも止まるよう、シェルの子として動かす（監視のシナリオで止める）
CMD ["sh", "-c", "python3 /app/server.py; exit 0"]
