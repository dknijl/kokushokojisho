FROM node:24.11.1-alpine@sha256:682368d8253e0c3364b803956085c456a612d738bd635926d73fa24db3ce53d7 AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend .
COPY packages /packages
COPY scripts/sdk-manifest.mjs /scripts/sdk-manifest.mjs
RUN npm run check && npm run build && npm run build:sdk
FROM nginx:1.28.0-alpine@sha256:30f1c0d78e0ad60901648be663a710bdadf19e4c10ac6782c235200619158284
COPY config/nginx.conf /etc/nginx/nginx.conf
COPY config/api-proxy.conf /etc/nginx/api-proxy.conf
COPY --from=build /app/dist /usr/share/nginx/html
COPY docs/api.md docs/openapi-v1.yaml docs/integration.md docs/privacy.md /usr/share/nginx/html/docs/
EXPOSE 8080
