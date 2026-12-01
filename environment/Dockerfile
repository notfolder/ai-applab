# 環境のイメージ: claudecodeui（公開されている配布物をそのまま）、Claude Code、Git の道具、入れ子の Docker、applab コマンド
FROM node:22-bookworm

ARG GLAB_VERSION=1.133.0

# node-pty などのビルドに要る道具、基本コマンド、Docker Engine と compose のプラグイン、gh、glab
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential python3 python3-setuptools \
      git openssh-client jq ripgrep sqlite3 zip unzip tree vim-tiny \
      ca-certificates curl gnupg iptables procps \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /etc/apt/keyrings/githubcli.gpg \
    && chmod a+r /etc/apt/keyrings/docker.asc /etc/apt/keyrings/githubcli.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" > /etc/apt/sources.list.d/docker.list \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list \
    && apt-get update && apt-get install -y --no-install-recommends \
      docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin gh \
    && curl -fsSL -o /tmp/glab.deb "https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/packages/generic/glab/${GLAB_VERSION}/glab_${GLAB_VERSION}_linux_$(dpkg --print-architecture).deb" \
    && dpkg -i /tmp/glab.deb && rm /tmp/glab.deb \
    && rm -rf /var/lib/apt/lists/*

# claudecodeui は版を固定し、ファイルを書き換えない
ARG CLOUDCLI_VERSION=1.37.11
RUN npm install -g --no-audit --no-fund \
      @cloudcli-ai/cloudcli@${CLOUDCLI_VERSION} \
      @anthropic-ai/claude-code \
    && cloudcli --version

# 環境の利用者（node、番号 1000）が入れ子の Docker を使えるようにする。
# /workspace は root の持ち物、権限 0755 にする（環境の利用者は直下に書き込めない）。
# 作業フォルダ（/workspace/<環境の名前>）と worktree のフォルダは、基盤がマウントする
RUN usermod -aG docker node \
    && mkdir -p /home/node /workspace /mnt/nas /usr/local/lib/applab \
    && chown node:node /home/node \
    && chown root:root /workspace \
    && chmod 0755 /workspace

COPY tools/applab.py tools/applab_secrets.py /usr/local/lib/applab/
COPY scripts/applab /usr/local/bin/applab
COPY scripts/entrypoint.sh /usr/local/bin/applab-entrypoint
COPY scripts/check-unsaved.sh /usr/local/bin/applab-check-unsaved
RUN chmod 0755 /usr/local/bin/applab /usr/local/bin/applab-entrypoint /usr/local/bin/applab-check-unsaved

ENV HOST=0.0.0.0 \
    SERVER_PORT=3001 \
    WORKSPACES_ROOT=/workspace
WORKDIR /workspace
EXPOSE 3001

ENTRYPOINT ["/usr/local/bin/applab-entrypoint"]
