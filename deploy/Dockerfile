# Imagem única para API (FastAPI/uvicorn) e interface (Streamlit).
# O mesmo container vira dois serviços no docker-compose, mudando só o comando.
#
# Contexto de build = raiz do repositório (ver docker-compose.yml).
FROM python:3.11-slim

# Embeddings locais (sentence-transformers + torch) são pesados (~GB) e o KVM 2
# não tem GPU. Por padrão NÃO são instalados (busca usa o backend leve). Para
# habilitar a busca semântica real: build com --build-arg INSTALL_EMBEDDINGS=true
# e defina EMBED_MODEL no .env.
ARG INSTALL_EMBEDDINGS=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SUPORTE_DATA_DIR=/app/data

WORKDIR /app

# 1) Dependências (camada cacheável): copia só o necessário para instalar.
COPY pyproject.toml ./
COPY src ./src
RUN pip install --upgrade pip \
 && pip install ".[web]" \
 && if [ "$INSTALL_EMBEDDINGS" = "true" ]; then pip install ".[embeddings]"; fi

# 2) Artefatos de runtime.
COPY app.py ./
COPY data ./data

# Usuário não-root.
RUN useradd --create-home --uid 10001 appuser \
 && chown -R appuser:appuser /app
USER appuser

# API: 8000 · Streamlit: 8501 (expostos só na rede interna do Compose).
EXPOSE 8000 8501

# Comando padrão = API; o serviço "app" sobrescreve para o Streamlit.
CMD ["uvicorn", "suporte.api:app", "--host", "0.0.0.0", "--port", "8000"]
