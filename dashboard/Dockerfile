FROM python:3.14.6-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates postgresql-client \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY README.md pyproject.toml ./
COPY src/nfl_prediction_engine/ ./src/nfl_prediction_engine/
COPY dashboard/*.py ./dashboard/
RUN python -m pip install --no-cache-dir '.[audit,dashboard]'

RUN useradd --create-home --uid 10001 dashboard
USER dashboard
ENV PORT=8501 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
EXPOSE 8501
HEALTHCHECK CMD python -c 'import os, urllib.request; urllib.request.urlopen("http://127.0.0.1:" + os.environ["PORT"] + "/_stcore/health", timeout=4)'
CMD ["sh", "-c", "exec python -m streamlit run dashboard/app.py --server.address=0.0.0.0 --server.port=\"$PORT\" --server.headless=true"]
