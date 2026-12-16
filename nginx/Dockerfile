# Build konteksti — loyiha ildizi (docker-compose.yml: context: .)
# Mini App va panel shu yerda yig'iladi, nginx ularni statik fayl sifatida beradi.

FROM node:22-bookworm-slim AS miniapp
WORKDIR /src
COPY miniapp/package.json miniapp/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY miniapp/ ./
RUN npm run build

FROM node:22-bookworm-slim AS panel
WORKDIR /src
COPY panel/package.json panel/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY panel/ ./
RUN npm run build

FROM nginx:1.27-alpine
ENV TZ=Asia/Tashkent
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=miniapp /src/dist /usr/share/nginx/html/miniapp
COPY --from=panel /src/dist /usr/share/nginx/html/panel
