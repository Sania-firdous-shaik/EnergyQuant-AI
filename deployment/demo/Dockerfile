FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /service
COPY deployment/demo/requirements.txt /service/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app /service/backend/app
COPY documentation/knowledge /service/documentation/knowledge
COPY deployment/demo/research.json.gz /service/deployment/demo/
USER 65534:65534
WORKDIR /service/backend
CMD ["sh","-c","exec uvicorn app.public_demo:app --host 0.0.0.0 --port ${PORT:-8000} --limit-concurrency 24 --no-access-log"]
