# 模擬の AI サーバー（E2E の mock モード用）。AI の API の会話の要求に、決まった文章の返事を返す
FROM python:3.14-slim
RUN pip install --no-cache-dir fastapi==0.165.0 uvicorn==0.54.0
COPY mock_ai_server.py /app/mock_ai_server.py
WORKDIR /app
EXPOSE 8000
CMD ["uvicorn", "mock_ai_server:app", "--host", "0.0.0.0", "--port", "8000"]
