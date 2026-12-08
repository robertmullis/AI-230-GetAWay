FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY data/ data/
COPY src/ src/

RUN useradd --create-home app
USER app

WORKDIR /app/src

CMD exec gunicorn --bind :${PORT:-8080} --workers 1 --threads 4 --timeout 60 app:app
