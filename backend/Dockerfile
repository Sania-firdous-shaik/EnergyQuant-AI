FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1
WORKDIR /service
ARG INSTALL_R=false
ARG INSTALL_VECTOR=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && if [ "$INSTALL_R" = "true" ]; then apt-get install -y --no-install-recommends r-base-core r-cran-forecast r-cran-tseries r-cran-jsonlite r-cran-ggplot2; fi \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt /service/
RUN --mount=type=cache,target=/root/.cache/pip if [ "$INSTALL_VECTOR" = "true" ]; then pip install -r requirements-vector.txt; else pip install -r requirements.txt; fi
COPY backend /service/backend
COPY analytics-r /service/analytics-r
COPY documentation/knowledge /service/documentation/knowledge
COPY datasets/sample /service/datasets/sample
COPY datasets/benchmark /service/datasets/benchmark
WORKDIR /service/backend
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
