FROM python:3.13-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV TZ=Europe/Berlin

RUN apt-get update && apt-get install -y \
    chromium \
    chromium-driver \
    python3-gpiozero \
    i2c-tools \
    python3-smbus \
    tzdata \
    && rm -rf /var/lib/apt/lists/*

RUN ln -snf /usr/share/zoneinfo/Europe/Berlin /etc/localtime \
    && echo Europe/Berlin > /etc/timezone

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN cd /app/app/Freenove_Kit/Libs/Python-Libs && \
    tar zxvf ADCDevice-1.0.3.tar.gz && \
    cd ADCDevice-1.0.3 && \
    pip install .

CMD ["python", "-u", "app/termin_checker.py"]