FROM python:3.13-slim

WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium

ENV DEMO_MODE=true
ENV PLAYWRIGHT_HEADLESS=true
EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.orchestrator:app --host 0.0.0.0 --port ${PORT:-8000}"]
