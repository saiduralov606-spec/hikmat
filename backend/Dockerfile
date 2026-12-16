FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Tashkent

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# uploads volume'i shu papkaga ulanadi; egasi appuser bo'lmasa fayl yozib bo'lmaydi
RUN useradd --create-home appuser \
    && mkdir -p /app/uploads \
    && chown appuser:appuser /app/uploads
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
