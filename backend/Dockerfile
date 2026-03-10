FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

ARG INSTALL_ML_DEPS=0

COPY backend/requirements-app.txt /tmp/requirements-app.txt
COPY backend/requirements-ml.txt /tmp/requirements-ml.txt

RUN pip install -r /tmp/requirements-app.txt \
    && if [ "${INSTALL_ML_DEPS}" = "1" ]; then pip install -r /tmp/requirements-ml.txt; fi

COPY backend /app/backend
COPY runtime/metro /app/runtime/metro

RUN mkdir -p /app/runtime/artifacts /app/runtime/logs /app/runtime/runs

ENV METRO_PACK_ROOT=/app \
    METRO_BACKEND_ROOT=/app/backend \
    METRO_SOURCE_ROOT=/app/backend/src \
    METRO_RUNTIME_DIR=/app/runtime \
    METRO_ARTIFACT_ROOT=/app/runtime/artifacts \
    METRO_THIRD_PARTY_DIR=/app/runtime/metro \
    METRO_PACK_ALLOW_TASK_EXECUTION=0

EXPOSE 8080

CMD ["uvicorn", "metro_pack_service.main:app", "--app-dir", "/app/backend/src", "--host", "0.0.0.0", "--port", "8080"]
