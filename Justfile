tag := 'react-fastapi-container'

# List available recipes
list:
    @just --list --unsorted

# Install all project dependencies
install:
    uv sync --dev
    pnpm --dir frontend install

alias i := install

# Apply all pending database migrations
migrate:
    uv run alembic upgrade head

# Start the non-persistent Redis service for development and tests
redis port='6379':
    #!/usr/bin/env bash
    set -euo pipefail
    compose="$(just --quiet compose-command)"
    REDIS_PORT="{{ port }}" "$compose" up -d redis
    echo "Redis is available at redis://localhost:{{ port }}/0."

# Format backend and frontend source code
format:
    uv run ruff format backend
    pnpm --dir frontend exec prettier --write --log-level silent .

# Check formatting, linting and types without modifying files
lint target='all':
    #!/usr/bin/env sh
    set -eu
    if [ "{{ target }}" = "all" ] || [ "{{ target }}" = "backend" ]; then
        uv run ruff format --check backend
        uv run ruff check backend
    fi
    if [ "{{ target }}" = "all" ] || [ "{{ target }}" = "frontend" ]; then
        pnpm --dir frontend run format:check
        pnpm --dir frontend run lint
        pnpm --dir frontend exec tsc -b
    fi
    case "{{ target }}" in
        all | backend | frontend) ;;
        *)
            echo "Invalid target: {{ target }}. Use 'backend', 'frontend' or 'all'." >&2
            exit 1
            ;;
    esac

# Run the same verification gate used by CI
check:
    uv lock --check
    just lint
    just test backend
    just test frontend

# Select the container engine used by the build and start recipes.
[private]
container-engine:
    #!/usr/bin/env sh
    set -eu

    # An explicit value lets users choose Podman even when both CLIs are installed.
    if [ -n "${CONTAINER_ENGINE:-}" ]; then
        case "${CONTAINER_ENGINE}" in
            docker | podman)
                printf '%s\n' "${CONTAINER_ENGINE}"
                exit 0
                ;;
            *)
                echo "Invalid CONTAINER_ENGINE: ${CONTAINER_ENGINE}. Use 'docker' or 'podman'." >&2
                exit 1
                ;;
        esac
    fi

    # Prefer a reachable Docker daemon for backwards compatibility. Merely
    # finding the docker CLI is insufficient on machines that use Podman
    # Desktop, because the installed CLI can outlive its stopped daemon.
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
        echo docker
    elif command -v podman >/dev/null 2>&1 && podman info >/dev/null 2>&1; then
        echo podman
    else
        echo "No running container engine found. Start Docker Desktop or Podman Desktop, or set CONTAINER_ENGINE." >&2
        exit 1
    fi

# Select the Compose frontend that matches the running container engine.
[private]
compose-command:
    #!/usr/bin/env sh
    set -eu
    engine="$(just --quiet container-engine)"
    case "$engine" in
        docker)
            command_name=docker-compose
            ;;
        podman)
            command_name=podman-compose
            ;;
    esac
    if ! command -v "$command_name" >/dev/null 2>&1; then
        echo "$command_name is required for $engine. Install Docker Compose or Podman Compose." >&2
        exit 1
    fi
    printf '%s\n' "$command_name"

# Build the production container
build:
    #!/usr/bin/env sh
    set -eu
    engine="$(just --quiet container-engine)"
    if [ "$engine" = "podman" ]; then
        "$engine" build --format docker -f docker/Dockerfile -t {{ tag }} .
    else
        "$engine" build -f docker/Dockerfile -t {{ tag }} .
    fi

# Run the production container stack on a specified host port; Default port: 8080
start port='8080':
    #!/usr/bin/env bash
    set -euo pipefail
    compose="$(just --quiet compose-command)"
    export HOST_PORT="{{ port }}"
    "$compose" up web

# Run a project target in development mode
develop target:
    #!/usr/bin/env sh
    if [ "{{ target }}" = "frontend" ]; then
        pnpm --dir frontend run dev
    elif [ "{{ target }}" = "backend" ]; then
        uv run react-fastapi-app serve --host 127.0.0.1 --port 8000 --reload
    else
        echo "Invalid target: {{ target }}. Use 'frontend' or 'backend'."
        exit 1
    fi

alias dev := develop

# Run the project's test suites
test target='all':
    #!/usr/bin/env sh
    set -eu
    if [ "{{ target }}" = "all" ] || [ "{{ target }}" = "backend" ]; then
        uv run python -m pytest backend/tests
    fi
    if [ "{{ target }}" = "all" ] || [ "{{ target }}" = "frontend" ]; then
        pnpm --dir frontend run test
    fi
    case "{{ target }}" in
        all | backend | frontend) ;;
        *)
            echo "Invalid target: {{ target }}. Use 'backend', 'frontend' or 'all'." >&2
            exit 1
            ;;
    esac
