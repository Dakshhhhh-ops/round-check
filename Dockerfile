# Fallback for running Round Check anywhere Docker runs (local, a VPS, a Hugging Face Docker Space).
# Keys come in as environment variables at run time; none are baked into the image.
FROM python:3.12-slim

# Hugging Face Spaces run containers as UID 1000; harmless elsewhere.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR $HOME/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt
COPY --chown=user . .

# 7860 is the Hugging Face Spaces default; map any host port locally.
EXPOSE 7860
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:7860/_stcore/health')"
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--server.headless=true"]
