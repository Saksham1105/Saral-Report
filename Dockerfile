FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-demo.txt /app/requirements-demo.txt
RUN pip install --no-cache-dir --progress-bar off -r /app/requirements-demo.txt

COPY app/ /app/app/
COPY src/ /app/src/
COPY configs/ /app/configs/
COPY .streamlit/ /app/.streamlit/
COPY prompts/ /app/prompts/
COPY data/reference/clinical_ranges.yaml /app/data/reference/clinical_ranges.yaml
COPY docs/samples/ /app/docs/samples/
COPY ["sample data to test/", "/app/sample data to test/"]
COPY assets/fonts/noto/NotoSansDevanagari.ttf /app/app/static/NotoSansDevanagari.ttf
COPY assets/fonts/noto/OFL.txt /app/app/static/OFL.txt

ENV PYTHONPATH=/app

EXPOSE 8501

CMD ["streamlit", "run", "app/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
