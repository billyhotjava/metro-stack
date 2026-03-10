# dts-mlops API runtime image

FROM python:3.12-slim AS runtime
ARG METRO_REQUIREMENTS_FILE=requirements.txt

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DTS_MLOPS_API_PORT=8080 \
    DTS_MLOPS_REPO_ROOT=/opt/dts \
    DTS_MLOPS_RUNTIME_DIR=/opt/dts/services/dts-mlops/runtime

WORKDIR /opt/dts

# Copy API source and merged metro module/scripts.
COPY source/dts-mlops /opt/dts/source/dts-mlops
COPY services/dts-mlops /opt/dts/services/dts-mlops

RUN pip install -r /opt/dts/source/dts-mlops/requirements.txt \
    && test -f "/opt/dts/source/dts-mlops/metro/${METRO_REQUIREMENTS_FILE}" \
    && pip install -r "/opt/dts/source/dts-mlops/metro/${METRO_REQUIREMENTS_FILE}"

RUN mkdir -p /opt/dts/services/dts-mlops/runtime /opt/dts/worklog/v3.0.1/MLops/metro/raw

ENV PYTHONPATH=/opt/dts/source/dts-mlops:/opt/dts/source/dts-mlops/metro/src

EXPOSE 8080

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
