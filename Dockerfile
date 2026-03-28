# Plane CLI Docker Image for Synology NAS
FROM python:3.11-slim

LABEL maintainer="Plane CLI Team"
LABEL description="Plane CLI with Korean NLU support"

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -s /bin/bash plane

# Set working directory
WORKDIR /app

# Copy project files
COPY pyproject.toml .
COPY src/ ./src/
COPY README.md .

# Install the package
RUN pip install --no-cache-dir .

# Create directories for config and data
RUN mkdir -p /home/plane/.config/plane-cli \
    && mkdir -p /home/plane/.local/share/plane-cli \
    && chown -R plane:plane /home/plane

# Set environment variables
ENV PLANE_CONFIG_DIR=/home/plane/.config/plane-cli
ENV PLANE_DATA_DIR=/home/plane/.local/share/plane-cli
ENV PYTHONUNBUFFERED=1

# Switch to non-root user
USER plane
WORKDIR /home/plane

# Default entrypoint
ENTRYPOINT ["plane"]
CMD ["--help"]