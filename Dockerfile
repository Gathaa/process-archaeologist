FROM node:22-slim AS web
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
COPY policies ../policies
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home app
COPY --from=web /build/web/dist ./web
ENV WEB_DIR=/app/web
USER app
EXPOSE 8000
CMD ["uvicorn", "process_archaeologist.api:app", "--host", "0.0.0.0", "--port", "8000"]
