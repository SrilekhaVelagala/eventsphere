# EventSphere Frontend Multi-Stage Dockerfile
# Build from repository root: docker compose build frontend
# Matches local Node major version (22)

FROM node:22-alpine AS builder
WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM nginx:1.27-alpine

ENV PORT=80 \
    ENVIRONMENT=production

COPY frontend/nginx.conf /etc/nginx/default.conf.template
COPY frontend/15-eventsphere-env.sh /docker-entrypoint.d/15-eventsphere-env.sh
RUN sed -i 's/\r$//' /docker-entrypoint.d/15-eventsphere-env.sh \
    && chmod +x /docker-entrypoint.d/15-eventsphere-env.sh

COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["sh", "-c", "wget -qO- http://127.0.0.1:${PORT:-80}/ >/dev/null"]

CMD ["nginx", "-g", "daemon off;"]
