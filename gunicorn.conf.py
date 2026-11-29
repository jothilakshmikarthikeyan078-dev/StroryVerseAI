"""Gunicorn production WSGI configuration for StoryVerse AI."""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"
# Keep 1 worker with 2 threads by default so SentenceTransformer + FAISS share memory safely on 512 MB instances.
workers = int(os.getenv("WEB_CONCURRENCY", "1"))
threads = int(os.getenv("GUNICORN_THREADS", "2"))
worker_class = "gthread"
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
keepalive = 5

# Periodic worker recycling bounds long-term PyTorch/FAISS heap growth
max_requests = int(os.getenv("GUNICORN_MAX_REQUESTS", "1000"))
max_requests_jitter = 100
limit_request_line = 4094
limit_request_fields = 100

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
