FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/gateway:/app/shared

COPY gateway/pyproject.toml /app/gateway/pyproject.toml

RUN pip install --no-cache-dir \
    "fastapi>=0.115.0,<1.0.0" \
    "uvicorn[standard]>=0.30.0,<1.0.0" \
    "sqlalchemy>=2.0.0,<3.0.0" \
    "pydantic>=2.0.0,<3.0.0" \
    "httpx>=0.27.0,<1.0.0" \
    "prometheus-client>=0.20.0,<1.0.0"

COPY shared /app/shared
COPY gateway /app/gateway

WORKDIR /app/gateway

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]