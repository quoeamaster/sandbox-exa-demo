# webapp: Vue + Vite SPA, compiled to static files.
# Build context: repo root (see compose.yaml).
#
# Final image = the built SPA served by unprivileged nginx (port 8080). Usually you do NOT run it:
# search.dockerfile copies /usr/share/nginx/html out of this image and serves the SPA itself.
# It is still runnable on its own (e.g. behind an ingress or a CDN origin in k8s/k3s).

# ---- build ----
FROM node:24-bookworm-slim AS build
WORKDIR /src

# Install deps first (cached until package*.json changes).
COPY webapp/package.json webapp/package-lock.json ./
RUN npm ci

COPY webapp/ ./
RUN npm run build          # vite build -> /src/dist

# ---- runtime (static) ----
FROM nginxinc/nginx-unprivileged:1.27-alpine

# SPA fallback: unknown paths return index.html so client-side routes work on reload.
RUN printf '%s\n' \
  'server {' \
  '  listen 8080;' \
  '  root /usr/share/nginx/html;' \
  '  location / { try_files $uri $uri/ /index.html; }' \
  '}' > /etc/nginx/conf.d/default.conf

COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
