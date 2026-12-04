FROM node:20-alpine AS builder

ARG ALPINE_MIRROR=mirrors.tuna.tsinghua.edu.cn
ARG NPM_REGISTRY=https://registry.npmmirror.com
ARG VITE_SITE_BASE_URL=/
ARG VITE_STATIC_PATH=
ARG VITE_FORCE_THEME=
ARG VITE_FORCE_LOCALE=
ARG VITE_SITE_NAME=__UNSET__
ARG VITE_SITE_ORGANIZATION_NAME=__UNSET__
ARG VITE_SITE_GROUP_NAME=__UNSET__
ARG VITE_SITE_COPYRIGHT=__UNSET__
ARG VITE_MAIL_ENABLED=__UNSET__

ENV VITE_SITE_BASE_URL=${VITE_SITE_BASE_URL}
ENV VITE_STATIC_PATH=${VITE_STATIC_PATH}
ENV VITE_FORCE_THEME=${VITE_FORCE_THEME}
ENV VITE_FORCE_LOCALE=${VITE_FORCE_LOCALE}
ENV VITE_SITE_NAME=${VITE_SITE_NAME}
ENV VITE_SITE_ORGANIZATION_NAME=${VITE_SITE_ORGANIZATION_NAME}
ENV VITE_SITE_GROUP_NAME=${VITE_SITE_GROUP_NAME}
ENV VITE_SITE_COPYRIGHT=${VITE_SITE_COPYRIGHT}
ENV VITE_MAIL_ENABLED=${VITE_MAIL_ENABLED}

RUN if [ -n "${ALPINE_MIRROR}" ]; then \
      sed -i "s/dl-cdn.alpinelinux.org/${ALPINE_MIRROR}/g" /etc/apk/repositories; \
    fi

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json* ./frontend/
COPY frontend ./frontend
# Read at image build time for the public SITE/UI/MAIL subset only.
# The Vite plugin refuses to import this file into the browser bundle.
COPY config.example.json config*.json ./

RUN if [ -f config.prod.json ]; then \
      cp config.prod.json config.json; \
    elif [ -f config.json ]; then \
      echo "Using config.json from build context"; \
    elif [ -f config.example.json ]; then \
      cp config.example.json config.json; \
      echo "Using config.example.json as config.json"; \
    else \
      echo "No config file found (config.prod.json, config.json, or config.example.json)" >&2; \
      exit 1; \
    fi

WORKDIR /app/frontend

RUN npm config set registry "${NPM_REGISTRY}" || true

RUN if [ -d "/app/npm_cache" ] && [ -n "$(ls -A /app/npm_cache 2>/dev/null)" ]; then \
      mkdir -p /root/.npm && cp -r /app/npm_cache/* /root/.npm/ 2>/dev/null || true; \
      echo "Using offline npm cache"; \
    else \
      echo "npm_cache not found, will download packages"; \
    fi && \
    npm ci --prefer-offline --no-audit || npm ci --no-audit

RUN npm run build

FROM nginx:alpine

ARG ALPINE_MIRROR=mirrors.tuna.tsinghua.edu.cn

RUN if [ -n "${ALPINE_MIRROR}" ]; then \
      sed -i "s/dl-cdn.alpinelinux.org/${ALPINE_MIRROR}/g" /etc/apk/repositories; \
    fi

COPY --from=builder /app/static/browser /usr/share/nginx/html
COPY frontend/docker-entrypoint.sh /docker-entrypoint.d/40-generate-nginx-conf.sh
COPY frontend/nginx /etc/nginx/conf-templates
COPY frontend/nginx/00-client-ip-map.conf /etc/nginx/conf.d/00-client-ip-map.conf
RUN chmod +x /docker-entrypoint.d/40-generate-nginx-conf.sh

ENV FRONTEND_BASE_PATH=/ \
    BACKEND_UPSTREAM=backend:8077

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
