FROM python:3.12-alpine

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY static ./static

ENV DATA_DIR=/app/data
EXPOSE 8088

CMD ["python", "app.py"]
