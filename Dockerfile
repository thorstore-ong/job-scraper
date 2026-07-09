FROM python:3.11-slim

RUN apt-get update && apt-get install -y cron && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY job_scraper.py .

COPY crontab.txt /etc/cron.d/job-scraper-cron
RUN chmod 0644 /etc/cron.d/job-scraper-cron && crontab /etc/cron.d/job-scraper-cron

RUN touch /var/log/cron.log

CMD cron && tail -f /var/log/cron.log