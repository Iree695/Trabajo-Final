FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements-web.txt ./
RUN python -m pip install --no-cache-dir -r requirements-web.txt

COPY piano_twin/ ./piano_twin/
COPY practice_mate/ ./practice_mate/
COPY practice_web/server.py practice_web/web_engine.py ./practice_web/
COPY practice_web/dist/ ./practice_web/dist/

RUN mkdir -p /app/practice_web/.local-data/history \
    && chown -R 10001:10001 /app/practice_web/.local-data

USER 10001:10001
EXPOSE 8768

CMD ["python", "-m", "practice_web.server", "--container", "--port", "8768"]
