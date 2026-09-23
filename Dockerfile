# ==============================================================================
# Dockerfile: CSE-AI-04 Rider Behaviour Analysis Microservice Engine
# Parent Initiative: Connected Hybrid Electric Vehicle (HEV) Industrial Telematics
# ==============================================================================

FROM python:3.10-slim-bookworm AS base

# Prevent Python from writing .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install system dependencies required for scientific computing, PostgreSQL client, and PDF reporting
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    libpq-dev \
    libpango-1.0-0 \
    libharfbuzz0b \
    libpangoft2-1.0-0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install python packages
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source code and configurations
COPY configs/ /app/configs/
COPY contracts/ /app/contracts/
COPY src/ /app/src/
COPY tests/ /app/tests/

# Create data, models, and reports directories inside container
RUN mkdir -p /app/data/raw /app/data/processed /app/data/synthetic \
             /app/models/baseline /app/models/deep_learning /app/models/scaler \
             /app/reports/sample_reports

# Expose FastAPI REST and WebSocket port
EXPOSE 8000

# Default command: launch FastAPI server with Uvicorn
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
