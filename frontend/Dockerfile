# The web app for the team trial: Bun builds it, nginx serves it over https and forwards /api (including
# the exam clock's WebSockets) to the API. Day-to-day work uses the Vite dev server instead
# (docker-compose.override.yml). Both images are built for Intel/AMD and Apple Silicon.
FROM oven/bun:1.4.3-alpine AS build
WORKDIR /app
COPY package.json bun.lock bunfig.toml ./
RUN bun install --frozen-lockfile
COPY . .
RUN bun --bun run build

# The web app online (docs/deploy.md): Caddy serves it and forwards /api to the API, and gets a
# real https certificate from Let's Encrypt by itself, so no laptop has to install anything.
FROM caddy:2.11.9-alpine AS cloud
COPY caddy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv

# The web app for the lab's Wi-Fi (the default, last stage)
FROM nginx:1.29.3-alpine
# openssl makes the https certificate at start-up (nginx/certs.sh, run by the image's entrypoint)
RUN apk add --no-cache openssl
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY nginx/certs.sh /docker-entrypoint.d/15-labexam-certs.sh
COPY --from=build /app/dist /usr/share/nginx/html
