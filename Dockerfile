FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
RUN python -m pip install --upgrade pip && \
    python -m pip install ".[all]"

COPY . .

EXPOSE 8000
CMD ["uvicorn", "quant_mvp.main:app", "--host", "0.0.0.0", "--port", "8000"]

