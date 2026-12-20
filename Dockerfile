# Hugging Face Spaces Docker configuration for CampusAssist AI (Port 7860)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TF_CPP_MIN_LOG_LEVEL=2 \
    HOME=/home/user \
    PATH="/home/user/.local/bin:$PATH"

WORKDIR /app

# Create non-root user (UID 1000 required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

COPY --chown=user:user requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user . .

# Pre-train TensorFlow MLP & initialize SQLite DB during image build for fast startup
RUN python -c "from pathlib import Path; from ai.agent import CampusAgent; CampusAgent(Path('.'))" \
    && chown -R user:user /app

USER user

EXPOSE 7860

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
