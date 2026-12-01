FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG DEFAULT_API_URL=https://api-agentix.duckdns.org
ARG DEFAULT_WS_URL=wss://api-agentix.duckdns.org/ws/chat/
ARG VITE_API_BASE_URL
ARG VITE_WS_BASE_URL
RUN VITE_API_BASE_URL="${VITE_API_BASE_URL:-$DEFAULT_API_URL}" \
    VITE_WS_BASE_URL="${VITE_WS_BASE_URL:-$DEFAULT_WS_URL}" \
    npm run build

FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
