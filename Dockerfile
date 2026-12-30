FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ind && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend frontend
RUN useradd -m app && mkdir /data && chown app /data
USER app
ENV FOODWISE_DB=/data/foodwise.db OMP_THREAD_LIMIT=1
WORKDIR /srv/backend
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
