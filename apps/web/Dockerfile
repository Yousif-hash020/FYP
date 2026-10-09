FROM mirror.gcr.io/library/node:24.12.0-bookworm-slim@sha256:7326fb2dbdce998edd72140946851be64ef4a643e8715e138ca467e8e9d92c99 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
ARG VITE_RUNTIME_MODE=production
ARG VITE_ENABLE_LEGACY_API=false
ENV VITE_RUNTIME_MODE=${VITE_RUNTIME_MODE} VITE_ENABLE_LEGACY_API=${VITE_ENABLE_LEGACY_API}
RUN npm run build

FROM mirror.gcr.io/library/nginx:1.29-alpine@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
RUN chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx /var/run
USER nginx
EXPOSE 8080

