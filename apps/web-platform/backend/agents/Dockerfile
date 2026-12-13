FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY apps/web-platform/backend/agents/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY apps/web-platform/backend/agents/ .

# The worker only needs to write its own runtime data.  Do not run an
# internet-facing/background automation process as the image's root user.
RUN addgroup --system app && adduser --system --ingroup app --home /app app \
    && mkdir -p /app/data \
    && chown -R app:app /app

USER app

CMD ["python", "worker_loop.py"]
