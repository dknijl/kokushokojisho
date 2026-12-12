FROM python:3.13.9-slim@sha256:326df678c20c78d465db501563f3492d17c42a4afe33a1f2bf5406a1d56b0e86
WORKDIR /app
COPY etl/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir -r /app/requirements.lock
COPY etl /app/etl
RUN pip install --no-cache-dir --no-deps /app/etl
WORKDIR /workspace
ENTRYPOINT ["python", "-m", "kokusho_etl"]
