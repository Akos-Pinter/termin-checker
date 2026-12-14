FROM python:3.13-slim

WORKDIR /app

ENV TZ=Europe/Berlin
RUN apt-get update && apt-get install -y tzdata

RUN apt-get update && apt-get install -y \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "-u", "app/termin_checker.py"]