# Docker deployment

Full-stack containerisation of the AI-Native 6G Green Network Simulator.

```
  browser ──▶ frontend (nginx :80)
                   │  serves the Angular SPA
                   │  proxies /api, /docs, /redoc ──▶ backend (FastAPI :8000) ──▶ postgres :5432
```

Three services on one bridge network (`green6g-net`):

| Service    | Image base                        | Role                                              | Host port        |
|------------|-----------------------------------|---------------------------------------------------|------------------|
| `frontend` | `nginx-unprivileged:1.27-alpine`  | Serves the built Angular app, reverse-proxies API | `80` (public)    |
| `backend`  | `python:3.12-slim`                | FastAPI + simulation engine + scikit-learn        | `127.0.0.1:8000` |
| `postgres` | `postgres:16-alpine`              | Database (schema auto-loaded on first run)        | `127.0.0.1:5432` |

The browser only ever talks to nginx. Angular's production build calls a
relative `/api/v1` base, so nginx forwards those calls to the backend
same-origin — no CORS in the default topology. Only the frontend port is
published publicly; the backend and DB ports are bound to `127.0.0.1` for
local inspection and can be removed for a locked-down deployment.

## Run it

```bash
cd infra/docker
cp .env.example .env
#   edit .env — at minimum set a real JWT_SECRET_KEY (openssl rand -hex 32)
#   and change POSTGRES_PASSWORD
docker compose up -d --build
```

Then open **http://localhost**. Interactive API docs: **http://localhost/docs**.

Check status and logs:

```bash
docker compose ps
docker compose logs -f backend
```

Stop / tear down:

```bash
docker compose down           # keep the database volume
docker compose down -v        # also delete the database (fresh schema next up)
```

## How things fit together

- **Database schema** — `database/init/schema.sql` is mounted into the
  Postgres init directory and executed **once**, when the `postgres_data`
  volume is first created. To re-apply a changed schema, recreate the volume
  with `docker compose down -v`.
- **Configuration** — everything is driven by `infra/docker/.env`
  (see `.env.example`). The deployed containers do **not** read `backend/.env`,
  so the stack is decoupled from the local dev setup. The backend receives its
  config as environment variables; `DATABASE_URL` is assembled from the
  `POSTGRES_*` values so credentials live in one place.
- **Images** — both app images are multi-stage and run as non-root. The
  frontend image contains only static files on nginx (the Node build toolchain
  is discarded); the backend installs Python deps in a builder stage and copies
  only the resulting site-packages into a slim runtime.
- **Health** — every service has a healthcheck. `backend` waits for
  `postgres` to be healthy, and `frontend` waits for `backend`, so
  `docker compose up` brings the stack up in dependency order.

## Production notes

- Set a strong `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` in `.env`.
- Put a TLS-terminating proxy (or a platform load balancer) in front of the
  `frontend` service; nginx here listens on plain HTTP `:8080`.
- Back up the `green6g-postgres-data` volume.
