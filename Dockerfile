FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

# Copy application source code
COPY . .

# Default command (can be overridden by docker-compose)
CMD ["uvicorn", "services.synthetic_prod.app:app", "--host", "0.0.0.0", "--port", "8000"]
