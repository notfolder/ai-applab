# 本番環境のイメージ: 入れ子の Docker と docker compose だけ（claudecodeui、AI、Git の道具、applab は入れない）
FROM debian:bookworm-slim

# 環境のイメージと同じ取得元（Docker 社の apt）から、Docker Engine と compose のプラグインを入れる。
# buildx のプラグインも入れる（無いと docker compose の build が BuildKit を使わない古い作り方になり、環境と動きが変わるため）
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl iptables python3 coreutils \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
    && chmod a+r /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends \
      docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin \
    && apt-get purge -y curl && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /srv/applab/app /srv/applab/env /run/applab-relay
COPY scripts/entrypoint.sh /usr/local/bin/applab-production-entrypoint
RUN chmod 0755 /usr/local/bin/applab-production-entrypoint

ENTRYPOINT ["/usr/local/bin/applab-production-entrypoint"]
