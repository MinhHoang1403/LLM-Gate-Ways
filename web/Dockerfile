# Image Docker cho khối web (kế hoạch mục 10.1).
#
#   build : node, `npm ci` (cài đúng theo package-lock.json) rồi `npm run build` → dist/
#   chạy  : caddy chính thức (https://hub.docker.com/_/caddy): phục vụ dist/ ở /srv,
#           chuyển /api/* sang khối api theo Caddyfile.

FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
