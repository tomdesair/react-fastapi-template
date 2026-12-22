# React + FastAPI Template

A modern full-stack template featuring React for the frontend and FastAPI for
the backend, bundled together in a single Python container.

## Features

- **React frontend**
  - React 19 and TypeScript
  - TanStack Query for API caching and mutations
  - Dependency-free honeycomb color picker
  - Tailwind CSS and shadcn/ui components
  - Fast refresh during development
  - Optimized production build
- **FastAPI backend**
  - Python type hints and Pydantic models
  - Installed `react-fastapi-app` Click CLI (`serve` and `healthcheck`)
  - Versioned `/api/v1` REST API with offset pagination and HATEOAS links
  - SQLAlchemy-backed SQLite persistence
  - OpenAPI/Swagger documentation (`/api/docs`, `/api/openapi.json`)
  - Kubernetes liveness and readiness endpoints
- **Testing**
  - pytest and FastAPI `TestClient` for the backend
  - Vitest, jsdom, and React Testing Library for the frontend
- **Production ready**
  - Single-container deployment with Python 3.15 and Uvicorn
  - Multi-stage Docker build
  - Readiness-based Docker health check
  - Static file serving and efficient dependency caching

## Prerequisites

- [Node.js](https://nodejs.org/) 24 LTS or newer
- [pnpm](https://pnpm.io/installation) 12 or newer
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [just](https://github.com/casey/just)
- [Docker](https://www.docker.com/) with `docker-compose`, or
  [Podman](https://podman.io/) with `podman-compose`, for Compose and
  production container commands

Install Node.js with the installer for your operating system, or with your
preferred version manager. The remaining tools can be installed on macOS and
Linux with:

```bash
curl -fsSL https://get.pnpm.io/install.sh | sh -
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install rust-just
```

On Windows, use PowerShell:

```powershell
Invoke-WebRequest https://get.pnpm.io/install.ps1 -UseBasicParsing | Invoke-Expression
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv tool install rust-just
```

Restart the shell after installation, then confirm the tools are available:

```bash
node --version
pnpm --version
uv --version
just --version
```

Python does not need to be installed separately. uv reads `.python-version` and
installs the required Python 3.15.2 release when dependencies are synchronized.
A container engine is only required for the production commands.

## Install

Install frontend and backend dependencies:

```bash
just install
```

The frontend is a self-contained pnpm project under `frontend/`; the backend is
managed from the repository root by uv. The `just` recipes keep these separate
tooling contexts behind one public command interface.

## Using shadcn/ui

This project does not depend on a `shadcn` runtime package. shadcn/ui copies
component source code into the application instead of distributing components
from a shared library. The CLI configuration lives in
`frontend/components.json`, and installed component source lives under
`frontend/components/ui/`. Supporting packages used by those components, such
as Radix UI, `class-variance-authority`, `clsx`, and `tailwind-merge`, remain
normal entries in `frontend/package.json`.

The reusable `Button` component is included already. Import it through the
configured `@/` alias and customize it with the variants defined in its source:

```tsx
import { Button } from "@/components/ui/button";

<Button variant="outline" size="sm">
  Save
</Button>;
```

See [shadcn/ui - The Foundation for your Design
System](https://ui.shadcn.com/) for the project overview and browse the available
options in the [shadcn/ui component
catalog](https://ui.shadcn.com/docs/components). Each component page documents
its variants, accessibility behavior, and installation command.

To add a component that the application needs, run the CLI from `frontend/`:

```bash
cd frontend
pnpm dlx shadcn@latest add card
```

The CLI copies the component source directly into `components/ui/` in its native
flat layout (for example, `components/ui/card.tsx`) and installs any
dependencies required by that component. Keep shadcn/ui primitives flat under
`components/ui/` so `pnpm dlx shadcn add` works without manual moves and
`@/components/ui/<name>` imports stay valid. Component source is part of the
application, so review and customize it just like any other local code.

## Development

The frontend and backend run independently during development. Start them in
separate terminals:

```bash
just develop backend
just develop frontend
```

The FastAPI server runs at `http://localhost:8000` (started via
`uv run react-fastapi-app serve --host 127.0.0.1 --port 8000 --reload`), with
documentation at `http://localhost:8000/api/docs`. Vite runs at
`http://localhost:5173` and proxies `/api` requests to FastAPI.

### CLI commands

`uv sync` installs the `react-fastapi-app` Click CLI into the virtual
environment:

```bash
uv run react-fastapi-app --help
uv run react-fastapi-app serve --help
uv run react-fastapi-app healthcheck --help
```

- `react-fastapi-app serve` runs Uvicorn with the `backend.server:create_production_app`
  factory (default `--host 0.0.0.0`, `--port 8080`). It also reads
  `UVICORN_WORKERS`, `UVICORN_LIMIT_CONCURRENCY`, `UVICORN_FORWARDED_ALLOW_IPS`,
  and `UVICORN_RELOAD`.
- `react-fastapi-app healthcheck` requests `--url` (default
  `http://127.0.0.1:8080/api/v1/health/ready`) with `--timeout` (default `3.0`
  seconds) and fails unless the endpoint returns HTTP 2xx JSON with
  `{"status": "ready"}`.

Backend settings are validated by Pydantic Settings. Copy `.env.example` to
`.env` for local overrides:

```bash
cp .env.example .env
```

`DATABASE_URL` can be set in `.env` or in the process environment. Process
environment variables take precedence over `.env`; the default remains
`sqlite:///./database.db`. The `.env` file is ignored by Git.

Start the local Redis service via Compose when needed:

```bash
just redis
```

Redis runs without persistence on `redis://localhost:6379/0` by default; pass a
different port with `just redis 6380`.

Apply pending database migrations before development or deployment:

```bash
just migrate
```

The container entrypoint runs this migration step once before starting any
Uvicorn workers. A failed migration stops container startup.

## Database migrations

Alembic owns schema changes and one-time data migrations. Application startup
does not create tables or seed data, which prevents Uvicorn workers from racing
during initialization.

To add a schema migration after changing SQLAlchemy models:

```bash
just migrate
uv run alembic revision --autogenerate -m "describe the schema change"
```

Review the generated file under `backend/migrations/versions/`, then apply and
verify it:

```bash
just migrate
uv run alembic check
```

Do not import live ORM models into version files for data migrations; define a
small migration-local `sqlalchemy.table` so old revisions remain stable as
application models evolve. Use `op.bulk_insert`, `op.execute`, or batch
operations for data and SQLite schema changes. SQLite migrations must be
reviewed carefully because unsupported `ALTER TABLE` operations are recreated
in batch mode.

The project starts with a fresh migration-managed database. Remove any
pre-Alembic `database.db` before applying the baseline migration. Commit each
migration with the model change it supports.

## Code quality

Format, lint, or run the full local CI verification gate:

```bash
just format
just lint
just check
```

Install the pre-commit hook, then optionally run all checks manually:

```bash
uv run pre-commit install
uv run pre-commit run --all-files
```

The checks use Ruff for Python, and Prettier plus ESLint for the frontend.

## Continuous integration

GitHub Actions runs `.github/workflows/ci.yml` for pull requests and pushes to
`main`. The workflow checks Python and frontend formatting and linting, runs all
backend and frontend tests, and builds the production container image with
Docker Buildx. The image is built for validation only and is not pushed to a
registry.

## Testing

Run both test suites, or select one target:

```bash
just test
just test backend
just test frontend
```

The tests cover persistent counters, health endpoints, duplicate color handling,
and the React UI's create, increment, and delete flows.

## Production

Build and run the production stack (`web` and `redis`) with Compose:

```bash
just build
just start
```

`just start` runs `docker-compose up web` (or `podman-compose up web`), which
starts the non-persistent Redis service first and waits for its health check.
Pass a different host port with `just start 3000` (sets `HOST_PORT`); set
`REDIS_PORT` to publish Redis on a different host port.

The application is available at `http://localhost:8080` by default:

- Frontend static files and `/api/*` requests are served by FastAPI.
- Versioned API endpoints live under `/api/v1` (for example,
  `/api/v1/counters`). Collections use offset pagination (`page`, `pageSize`,
  `q`) and return `Page<T>` envelopes with HATEOAS `links`.
- API documentation remains unversioned at `http://localhost:8080/api/docs`
  and `http://localhost:8080/api/openapi.json`.
- `/api/v1/health/alive` reports whether FastAPI is running.
- `/api/v1/health/ready` verifies that the configured database can execute a
  query (checked by the container `react-fastapi-app healthcheck` probe).

The default database is `database.db` in the working directory. Set
`DATABASE_URL` in the environment or `.env` to use a different SQLAlchemy
database URL. SQLite database files are excluded from version control.

The production entrypoint runs migrations once and then executes
`react-fastapi-app serve`, which accepts `UVICORN_WORKERS`,
`UVICORN_LIMIT_CONCURRENCY`, `UVICORN_FORWARDED_ALLOW_IPS`, and
`UVICORN_RELOAD`. The concurrency limit applies independently inside each
worker, so total connection capacity is the product of workers and the limit.
The worker count defaults to one and the concurrency limit defaults to
Uvicorn's setting.

The recipes detect a running Docker daemon first and otherwise fall back to a
running Podman daemon, selecting `docker-compose` or `podman-compose` to match.
Set `CONTAINER_ENGINE=podman` or `CONTAINER_ENGINE=docker` to choose an engine
explicitly, for example:

```bash
CONTAINER_ENGINE=podman just build
CONTAINER_ENGINE=podman just start
```

## Project structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml       # Formatting, linting, tests, and container build
├── backend/               # FastAPI backend
│   ├── counters/          # Counter model, Pydantic schemas, and routes
│   │   ├── models.py
│   │   ├── router.py
│   │   └── schemas.py
│   ├── health/            # Liveness and readiness routes
│   │   └── router.py
│   ├── migrations/        # Alembic environment and versioned migrations
│   │   ├── versions/
│   │   ├── env.py
│   │   └── runner.py
│   ├── tests/             # Flat backend test modules and shared fixtures
│   │   ├── conftest.py
│   │   ├── test_cli.py
│   │   ├── test_counters.py
│   │   └── test_health.py
│   ├── __init__.py
│   ├── cli.py             # Click CLI group (`serve` and `healthcheck`)
│   ├── config.py          # Typed settings and configuration fallbacks
│   ├── database.py        # SQLAlchemy engine, sessions, base, and lifecycle
│   ├── hateoas.py         # Shared Link, Page[T], and pagination helpers
│   └── server.py          # FastAPI composition and application lifecycle
├── frontend/              # React frontend
│   ├── assets/
│   ├── components/        # Feature components and shadcn/ui primitives
│   │   ├── app/
│   │   │   ├── App.css
│   │   │   ├── App.test.tsx
│   │   │   └── App.tsx
│   │   ├── counters/
│   │   │   ├── counter-card/
│   │   │   │   ├── CounterCard.test.tsx
│   │   │   │   └── CounterCard.tsx
│   │   │   └── honeycomb-color-picker/
│   │   │       ├── HoneycombColorPicker.css
│   │   │       ├── HoneycombColorPicker.test.tsx
│   │   │       └── HoneycombColorPicker.tsx
│   │   └── ui/
│   │       └── button.tsx
│   ├── lib/
│   ├── services/          # Typed HTTP clients, HATEOAS helpers, and Query keys
│   │   ├── counters.ts
│   │   └── hateoas.ts
│   ├── tests/
│   │   └── services/
│   │       ├── counters.test.ts
│   │       └── hateoas.test.ts
│   ├── components.json
│   ├── eslint.config.js
│   ├── index.css          # Tailwind imports and global theme/base styles
│   ├── index.html
│   ├── main.tsx
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── pnpm-workspace.yaml
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   └── vite.config.ts
├── AGENTS.md              # Guidance for AI agents
├── .env.example           # Safe local configuration template
├── .python-version        # Python runtime selected by uv
├── alembic.ini            # Alembic migration configuration
├── docker/
│   ├── Dockerfile         # Multi-stage production build
│   └── start.sh           # Validated Uvicorn production entrypoint
├── docker-compose.yml     # Local/production stack (web + non-persistent Redis)
├── Justfile               # Development, test, and build commands
├── pyproject.toml         # Backend package and dependency configuration
├── uv.lock                # Locked backend dependency graph
└── README.md              # This file
```

The backend uses `server.py` as its composition root. Shared SQLAlchemy setup
lives in `database.py`, while each API feature owns its models, Pydantic schemas,
and router under a dedicated package. Backend tests live under `tests/` and are
organized around the exposed API behavior.

The frontend keeps transport code in `services/`, feature UI in `components/`, and
shared shadcn/ui primitives in `components/ui/`. To make the codebase easier to
navigate, every non-`ui/` component lives in its own dedicated subdirectory with
explicit PascalCase filenames (`<ComponentName>.tsx`, optional
`<ComponentName>.css`, colocated `<ComponentName>.test.tsx`, and any
component-specific assets) with no barrel `index.tsx` files. Primitives under
`components/ui/` keep the shadcn CLI's native flat layout (such as
`components/ui/button.tsx`) so `pnpm dlx shadcn add` works without manual moves
and `@/components/ui/<name>` imports remain valid. `components/app/App.tsx`
composes feature components and TanStack Query state, while `main.tsx`
initializes the browser entry point. The frontend manifest, lockfile, HTML entry
point, Vite, TypeScript, ESLint, and shadcn configuration are colocated under
`frontend/`. Service tests live under `frontend/tests/services/` and verify HTTP
request contracts and errors. Use `@/` imports for modules beneath `frontend/`.
Keep component-specific CSS in `<ComponentName>.css` beside the component and
import it there. Reserve `index.css` for Tailwind imports, shared theme tokens,
and global base styles; utility-only components do not need a separate
stylesheet.

Python project metadata remains at the repository root as `pyproject.toml`,
`uv.lock`, and `.python-version`. Keeping uv and IDE discovery at the standard
root avoids extra `--project` flags throughout development and the container
build without creating a separately distributable Python project.

FastAPI handles `/api/*` routes and mounts the compiled `frontend/dist` bundle
for all other paths. Uvicorn serves both through one Python 3.15.2 process in
the production container, keeping frontend requests same-origin.

## License

MIT
