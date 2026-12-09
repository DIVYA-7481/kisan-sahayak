# Kisan Sahayak API. Build from the repo root (the app reads ../data and ../models and imports scripts/):
#   docker build -f backend/Dockerfile --build-arg ML=lite -t kisan-backend .
# ML=none  core API only (mock mode, /corpus/analyze, gazetteer)            ~250 MB
# ML=lite  + numpy, scikit-learn, gensim, sklearn-crfsuite (default)       ~600 MB
# ML=full  + CPU-only torch, transformers, sentencepiece, faiss-cpu        ~2.5 GB
FROM python:3.11-slim

ARG ML=lite
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
    PYTHONPATH=/app/backend:/app \
    HF_HOME=/app/.cache/huggingface

WORKDIR /app
COPY backend/requirements*.txt backend/
RUN pip install -r backend/requirements.txt \
 && case "$ML" in \
      none) ;; \
      lite) pip install -r backend/requirements-lite.txt ;; \
      full) pip install torch --index-url https://download.pytorch.org/whl/cpu \
            && pip install -r backend/requirements-ml.txt ;; \
      *) echo "ML must be none, lite or full (got '$ML')" >&2; exit 1 ;; \
    esac

COPY backend/ backend/
COPY scripts/ scripts/
COPY data/ data/
RUN mkdir -p models .cache/huggingface \
 && useradd --create-home --uid 1000 kisan \
 && chown -R kisan:kisan /app
USER kisan

WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
