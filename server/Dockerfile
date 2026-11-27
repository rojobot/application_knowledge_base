FROM python:3.11-slim
WORKDIR /app
COPY server/pyproject.toml ./
COPY server/server ./server
RUN pip install --no-cache-dir .
COPY server/alembic.ini ./
COPY server/migrations ./migrations
COPY local/generator ./local/generator
COPY data/collected/catalog ./data/collected/catalog
COPY data/collected/questionnaires ./data/collected/questionnaires
COPY data/collected/roles ./data/collected/roles
COPY local/viewer ./local/viewer
ENV ERP_ENV=prod
ENV ERP_REPO_ROOT=/app
EXPOSE 8000
CMD ["sh", "-c", "python -m alembic upgrade head && uvicorn server.app:create_app --factory --host 0.0.0.0 --port 8000"]