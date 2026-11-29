# SocialIQ API container: Node/Express backend + Python analytics + Flask ML service.
# Used by Render (see render.yaml). The frontend is deployed separately (Vercel).

# --- Stage 1: install the backend's Node dependencies
FROM node:22-bookworm-slim AS node-build
WORKDIR /app/backend
COPY backend/package.json backend/package-lock.json ./
RUN npm ci --omit=dev
COPY backend/ ./

# --- Stage 2: Python runtime with the Node binary copied in
FROM python:3.13-slim-bookworm
RUN apt-get update \
  && apt-get install -y --no-install-recommends libstdc++6 \
  && rm -rf /var/lib/apt/lists/*
COPY --from=node-build /usr/local/bin/node /usr/local/bin/node

WORKDIR /app
# Python packages go into analytics/venv, where the backend looks for its interpreter
COPY analytics/requirements.txt analytics/requirements.txt
RUN python -m venv analytics/venv \
  && analytics/venv/bin/pip install --no-cache-dir -r analytics/requirements.txt
COPY analytics/ analytics/
COPY --from=node-build /app/backend backend/
COPY deploy/start.sh start.sh

ENV NODE_ENV=production \
    FLASK_ANALYTICS_URL=http://127.0.0.1:5002 \
    PORT=10000
EXPOSE 10000
CMD ["sh", "/app/start.sh"]
