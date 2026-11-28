# E2E テスト用のコンテナ。ブラウザを自動で操作する道具（Playwright）と、SMB 共有と Docker を確かめる道具を入れる
FROM mcr.microsoft.com/playwright/python:v1.65.2-noble
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --break-system-packages \
      playwright==1.65.2 pytest==9.2.0 pytest-playwright==0.10.0 \
      smbprotocol==1.17.0 docker==7.2.0 httpx==0.29.0 "PyJWT[crypto]==2.15.1"
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /work
