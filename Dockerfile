FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY static ./static
COPY data ./data
# 7860 is the Hugging Face default; Render and Cloud Run pass their own PORT.
ENV PORT=7860
EXPOSE 7860
# Render, Hugging Face and similar hosts serve the app over https from behind a proxy.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
