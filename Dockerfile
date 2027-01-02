FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /code

# Copied first, so packages are only reinstalled when this file changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY migrations migrations
COPY knowledge knowledge
COPY app app

# Do not run the app as the admin user
RUN useradd --no-create-home gamex
USER gamex

# Update the tables, then start the server. Render sets PORT.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]