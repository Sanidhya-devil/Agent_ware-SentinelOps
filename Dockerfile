# SentinelOps Production Dockerfile
FROM python:3.12-slim

# Install git for repository operations
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir . uvicorn fastapi httpx

# Copy source code and configuration
COPY . .

# Expose FastAPI & Web Dashboard port
EXPOSE 8000

# Configure Git user for commits
RUN git config --global user.name "SentinelOps Bot" && \
    git config --global user.email "bot@sentinelops.dev"

# Run SentinelOps Production Webhook Server & Live Dashboard
CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
