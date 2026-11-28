# siteboon/claudecodeui (npm: @cloudcli-ai/cloudcli) の評価用イメージ
FROM node:22-bookworm

# node-pty / better-sqlite3 / bcrypt のビルドと、UI から使う基本コマンド
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential python3 python3-setuptools \
      git openssh-client jq ripgrep sqlite3 zip unzip tree vim-tiny \
    && rm -rf /var/lib/apt/lists/*

ARG CLOUDCLI_VERSION=1.37.11
RUN npm install -g --no-audit --no-fund \
      @cloudcli-ai/cloudcli@${CLOUDCLI_VERSION} \
      @anthropic-ai/claude-code \
    && cloudcli --version

# root ではなく一般ユーザー（node, uid 1000）で動かす
RUN mkdir -p /home/node/.claude /home/node/.cloudcli /workspace \
    && chown -R node:node /home/node /workspace
USER node
WORKDIR /workspace

ENV HOST=0.0.0.0 \
    SERVER_PORT=3001
EXPOSE 3001

CMD ["cloudcli", "start", "--port", "3001"]
