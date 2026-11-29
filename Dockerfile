# StoryVerse — Free-Tier Memory-Optimized Container Image (Flask + Gunicorn + CPU PyTorch + FAISS)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    TORCH_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2 \
    MALLOC_TRIM_THRESHOLD_=65536 \
    TOKENIZERS_PARALLELISM=false \
    WEB_CONCURRENCY=1 \
    GUNICORN_THREADS=2 \
    MAX_CACHED_STORY_INDEXES=3 \
    HF_HOME=/app/.cache/huggingface \
    HF_LOCAL_FILES_ONLY=true \
    UPLOAD_FOLDER=/tmp/storyverse_data/uploads \
    FAISS_INDEX_DIR=/tmp/storyverse_data/faiss_indexes \
    BACKUP_DIR=/tmp/storyverse_data/backups \
    PORT=5000 \
    AUTO_INIT_DB=true \
    AUTO_SEED_DEMO=true

WORKDIR /app

# Install libgomp1 (FAISS/OpenMP) and ca-certificates (TLS for external free MySQL like TiDB Cloud)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch wheel first to minimize image size & RAM overhead on 512 MB free tiers
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-cache SentenceTransformer embedding model inside image
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY . .

RUN mkdir -p /tmp/storyverse_data/uploads /tmp/storyverse_data/faiss_indexes /tmp/storyverse_data/backups && \
    chmod +x /app/entrypoint.sh

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"5000\")}/health', timeout=5)" || exit 1

CMD ["sh", "/app/entrypoint.sh"]
