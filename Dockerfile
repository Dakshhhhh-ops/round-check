# One image: builds the React frontend, then FastAPI serves /api/* and the built app at /.
# Keys come in as environment variables at run time; none are baked into the image.
FROM node:22-slim AS web
WORKDIR /web
COPY web/frontend/package.json web/frontend/package-lock.json ./
RUN npm ci
COPY web/frontend/ ./
RUN npm run build

FROM python:3.12-slim
# Hugging Face Spaces run containers as UID 1000; harmless elsewhere.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR $HOME/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt
COPY --chown=user . .
COPY --chown=user --from=web /web/dist web/frontend/dist

# 7860 is the Hugging Face Spaces default; PORT overrides it.
EXPOSE 7860
HEALTHCHECK CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\", \"7860\")}/api/health')"
CMD ["sh", "-c", "uvicorn web.backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
