FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/account-service:/app/shared

COPY account-service/pyproject.toml /app/account-service/pyproject.toml

RUN pip install --no-cache-dir \
    "fastapi>=0.115.0,<1.0.0" \
    "uvicorn[standard]>=0.30.0,<1.0.0" \
    "sqlalchemy>=2.0.0,<3.0.0" \
    "pydantic>=2.0.0,<3.0.0" \
    "prometheus-client>=0.20.0,<1.0.0"

COPY shared /app/shared
COPY account-service /app/account-service

WORKDIR /app/account-service

RUN mkdir -p /app/data

EXPOSE 8001

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]