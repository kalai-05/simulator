# =====================================================================
# Frontend image: build the Angular app, then serve it from nginx and
# reverse-proxy the API. Multi-stage so the ~500MB Node toolchain never
# reaches the final image — that ships only static files on a hardened,
# non-root nginx.
# =====================================================================

# ---- Build stage: compile the production bundle ----
# Debian-slim (not alpine) for the build: maximal native-module compatibility
# for anything in the toolchain that expects glibc. Node 20 matches the
# engine the lockfile was resolved against and satisfies Angular 20's
# >=20.19 requirement.
FROM node:20-bookworm-slim AS builder

WORKDIR /app

# Install deps first, in their own layer, so edits to source don't bust the
# npm cache. `npm ci` is reproducible (installs exactly the lockfile) and
# installs devDependencies too — the Angular CLI lives there and is needed to
# build, so NODE_ENV must stay unset here.
COPY package.json package-lock.json ./
RUN npm ci

# Now the sources. node_modules/dist/.angular are excluded via .dockerignore,
# so this cannot clobber the freshly installed, Linux-built dependencies.
COPY . .

# defaultConfiguration in angular.json is "production"; passing it explicitly
# documents intent and is robust to that default changing.
RUN npm run build -- --configuration production

# ---- Runtime stage: static files on unprivileged nginx ----
# nginx-unprivileged runs as uid 101 and listens on 8080, so no part of the
# container needs root — a meaningful hardening over the stock nginx image.
FROM nginxinc/nginx-unprivileged:1.27-alpine

# Site config (SPA fallback + API reverse proxy). Replaces the image default.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# The Angular build emits to dist/frontend/browser (see angular.json).
COPY --from=builder /app/dist/frontend/browser /usr/share/nginx/html

EXPOSE 8080

# busybox wget ships in the alpine base; hit nginx's own /healthz so this
# reflects frontend health rather than the backend's.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8080/healthz || exit 1

# CMD is inherited from the base image (nginx -g 'daemon off;').
