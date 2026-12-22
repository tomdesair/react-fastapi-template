import ipaddress
import json
from http.client import HTTPResponse
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

import click
import uvicorn

from backend.health.router import HEALTH_READY_PATH, HealthStatus

ALLOWED_HEALTHCHECK_SCHEMES = frozenset({"http", "https"})
DEFAULT_HEALTHCHECK_URL = f"http://127.0.0.1:8080{HEALTH_READY_PATH}"


def _validate_forwarded_allow_ips(
    ctx: click.Context,
    param: click.Parameter,
    value: str | None,
) -> str | None:
    del ctx, param
    if value is None:
        return None

    # Validate each entry strictly against IP/CIDR syntax so wildcards like `*`
    # or malformed tokens cannot broaden proxy header trust unexpectedly.
    tokens = [item.strip() for item in value.split(",")]
    if not tokens or any(not token for token in tokens):
        raise click.BadParameter(
            "Provide a comma-separated list of IP addresses or CIDRs."
        )

    for token in tokens:
        try:
            ipaddress.ip_network(token, strict=False)
        except ValueError as error:
            raise click.BadParameter(f"Invalid IP address or CIDR: {token}") from error

    return ",".join(tokens)


def _validate_healthcheck_url(url: str) -> None:
    parsed = urlsplit(url)
    # Restrict urlopen to HTTP(S) endpoints so operator typos or unexpected
    # environment values cannot accidentally open file:// or custom schemes.
    if parsed.scheme not in ALLOWED_HEALTHCHECK_SCHEMES or not parsed.netloc:
        raise click.ClickException(f"Health endpoint must use http or https: {url}")


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
def main() -> None:
    """Operational commands for the React + FastAPI application."""


@main.command("healthcheck")
@click.option(
    "--url",
    default=DEFAULT_HEALTHCHECK_URL,
    show_default=True,
    help="Health endpoint to request.",
)
@click.option(
    "--timeout",
    type=click.FloatRange(min=0.1),
    default=3.0,
    show_default=True,
    help="Request timeout in seconds.",
)
def healthcheck(url: str, timeout: float) -> None:
    """Request the API readiness endpoint and fail on an unhealthy response."""
    _validate_healthcheck_url(url)
    try:
        with urlopen(url, timeout=timeout) as response:  # noqa: S310 - operator-supplied CLI URL.
            _require_healthy_response(url, response)
    except HTTPError as error:
        raise click.ClickException(
            f"Health endpoint returned HTTP {error.code}: {url}"
        ) from None
    except (URLError, TimeoutError) as error:
        raise click.ClickException(f"Health endpoint is unavailable: {url}") from error
    click.echo("Healthy.")


def _require_healthy_response(url: str, response: HTTPResponse) -> None:
    if not 200 <= response.status < 300:
        raise click.ClickException(
            f"Health endpoint returned HTTP {response.status}: {url}"
        )
    # The readiness endpoint is JSON by contract. Checking the payload catches
    # a future proxy or stale route that returns an unrelated successful page.
    try:
        payload = json.load(response)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise click.ClickException(
            f"Health endpoint returned invalid JSON: {url}"
        ) from error
    if not isinstance(payload, dict) or payload.get("status") != HealthStatus.READY:
        raise click.ClickException(
            f"Health endpoint did not report ready status: {url}"
        )


@main.command("serve")
@click.option(
    "--host",
    default="0.0.0.0",  # noqa: S104 - the container is exposed through its explicit port mapping.
    show_default=True,
    help="Listen address.",
)
@click.option(
    "--port",
    type=click.IntRange(1, 65535),
    default=8080,
    show_default=True,
    help="Listen port.",
)
@click.option(
    "--workers",
    envvar="UVICORN_WORKERS",
    type=click.IntRange(min=1),
    default=1,
    show_default=True,
    help="Number of Uvicorn worker processes.",
)
@click.option(
    "--limit-concurrency",
    envvar="UVICORN_LIMIT_CONCURRENCY",
    type=click.IntRange(min=1),
    help="Maximum concurrent requests per worker.",
)
@click.option(
    "--forwarded-allow-ips",
    envvar="UVICORN_FORWARDED_ALLOW_IPS",
    callback=_validate_forwarded_allow_ips,
    help="Trusted proxy addresses or CIDRs.",
)
@click.option(
    "--reload",
    is_flag=True,
    envvar="UVICORN_RELOAD",
    help="Reload workers when Python source changes.",
)
def serve(
    host: str,
    port: int,
    workers: int,
    limit_concurrency: int | None,
    forwarded_allow_ips: str | None,
    reload: bool,
) -> None:
    """Run the FastAPI application with Uvicorn."""
    options: dict[str, Any] = {
        "factory": True,
        "host": host,
        "port": port,
        "workers": workers,
        "proxy_headers": True,
        "reload": reload,
    }
    if limit_concurrency is not None:
        options["limit_concurrency"] = limit_concurrency
    if forwarded_allow_ips is not None:
        options["forwarded_allow_ips"] = forwarded_allow_ips
    # Uvicorn expects its application import path, not a pre-created app, so
    # every worker owns a fresh lifespan and dependency pool.
    uvicorn.run("backend.server:create_production_app", **options)
