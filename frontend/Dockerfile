# The web app for the team trial: Bun builds it, nginx serves it and forwards /api (including
# the exam clock's WebSockets) to the API. Day-to-day work uses the Vite dev server instead
# (docker-compose.override.yml). Both images are built for Intel/AMD and Apple Silicon.
FROM oven/bun:1.4.3-alpine AS build
WORKDIR /app
COPY package.json bun.lock bunfig.toml ./
RUN bun install --frozen-lockfile
COPY . .
RUN bun --bun run build

FROM nginx:1.29.3-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
