FROM node:26.15.0-bookworm-slim@sha256:4a5807762790d6e489c993634938788d597859e636be4c5219f4f3690119ba2f AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend .
COPY packages /packages
COPY data/editorial/ /data/editorial/
COPY scripts/sdk-manifest.mjs /scripts/sdk-manifest.mjs
RUN npm run check && npm run build && npm run build:sdk
FROM nginx:1.28.0-alpine@sha256:30f1c0d78e0ad60901648be663a710bdadf19e4c10ac6782c235200619158284
COPY config/nginx.conf /etc/nginx/nginx.conf
COPY config/api-proxy.conf /etc/nginx/api-proxy.conf
COPY --from=build /app/dist /usr/share/nginx/html
COPY docs/openapi-v1.yaml /usr/share/nginx/html/docs/
EXPOSE 8080
