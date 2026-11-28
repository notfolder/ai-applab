# 模擬の Git サーバー（E2E の mock モード用）。dulwich に付属の配信機能で、テスト用のリポジトリを HTTP で配信する
FROM python:3.14-slim
RUN pip install --no-cache-dir dulwich==1.2.22
COPY mock_git_server.py /app/mock_git_server.py
WORKDIR /app
EXPOSE 8000
CMD ["python", "mock_git_server.py", "serve"]
