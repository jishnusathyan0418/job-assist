FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt constraints.txt ./
COPY sdk-python/ ./sdk-python/
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY migrations/ ./migrations/
COPY alembic.ini ./
COPY scripts/start_hosted.py ./scripts/start_hosted.py
COPY --from=frontend /build/dist ./frontend/dist/
RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["python", "scripts/start_hosted.py"]
