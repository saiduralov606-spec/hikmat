FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY hikmat_bot ./hikmat_bot
CMD ["python", "-m", "hikmat_bot"]
