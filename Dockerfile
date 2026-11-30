# 基盤のイメージ（FastAPI、画面の静的なファイル、共通のスキル）

# ---- 画面のビルド ----
FROM node:22-bookworm AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 基盤の本体 ----
FROM python:3.14-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
COPY external/docker/src/ /app/external/docker/src/
COPY external/claudecodeui/src/ /app/external/claudecodeui/src/
COPY external/mail/src/ /app/external/mail/src/
COPY external/nas/src/ /app/external/nas/src/
COPY external/skill-set-repository/src/ /app/external/skill-set-repository/src/
COPY environment/common-skills/ /app/common-skills/
ENV PYTHONPATH=/app/src:/app/external/docker/src:/app/external/claudecodeui/src:/app/external/mail/src:/app/external/nas/src:/app/external/skill-set-repository/src \
    PYTHONUNBUFFERED=1

# ---- 単体テストと結合テスト ----
FROM base AS test
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY environment/ /app/environment/
COPY tests/ /app/tests/
# 環境の中のコマンド（environment/tools）は、基盤のパッケージと同じ名前の applab.py を含むので PYTHONPATH に入れない。
# テストがファイルの場所から読み込む
ENV PYTHONPATH=/app/src:/app/external/docker/src:/app/external/claudecodeui/src:/app/external/mail/src:/app/external/nas/src:/app/external/skill-set-repository/src \
    PYTHONDONTWRITEBYTECODE=1
CMD ["pytest", "tests"]

# ---- 実行用 ----
FROM base AS runtime
COPY --from=frontend /build/dist/ /app/frontend-dist/
EXPOSE 8000
CMD ["uvicorn", "applab.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
