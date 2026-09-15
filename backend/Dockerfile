FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
COPY research/challenge2017_data.py ./research/challenge2017_data.py
COPY research/models/butqdb-sqi-v2-research.json research/models/challenge2017-noise-sqi-v1.json ./research/models/
RUN useradd --uid 10001 --create-home ecg && mkdir -p /app/data && chown -R ecg:ecg /app
USER ecg
EXPOSE 8000
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
