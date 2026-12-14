# Imagem da API: Python 3.14 + uv, camada de dependências em cache e usuário sem privilégios.
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app

# Dependências primeiro (cache de camada): só reinstala se o lock mudar.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY README.md ./
RUN uv sync --frozen --no-dev

# Roda sem root. O banco SQLite fica em /app/data, que o usuário `app` pode escrever.
RUN useradd --system --uid 1001 app && mkdir /app/data && chown app /app/data
USER app

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Saudável quando /health responde.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')" || exit 1

# Modo fábrica: a aplicação (e a chave do Gemini) só é criada ao subir o servidor.
CMD ["uvicorn", "lab.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
