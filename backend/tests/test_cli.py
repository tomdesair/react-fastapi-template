import io
from email.message import Message
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest
from click.testing import CliRunner

from backend.cli import main


def _mock_response(status: int, body: bytes) -> MagicMock:
    response = MagicMock()
    response.status = status
    stream = io.BytesIO(body)
    response.read.side_effect = stream.read
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


@pytest.mark.parametrize(
    "args", [["--help"], ["-h"], ["healthcheck", "--help"], ["serve", "--help"]]
)
def test_cli_help_options(args: list[str]) -> None:
    result = CliRunner().invoke(main, args)

    assert result.exit_code == 0
    assert "Usage:" in result.output


def test_healthcheck_succeeds_on_ready_response() -> None:
    response = _mock_response(200, b'{"status": "ready"}')
    with patch("backend.cli.urlopen", return_value=response) as urlopen_mock:
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code == 0
    assert "Healthy." in result.output
    urlopen_mock.assert_called_once_with(
        "http://127.0.0.1:8080/api/v1/health/ready",
        timeout=3.0,
    )


def test_healthcheck_fails_on_non_http_scheme() -> None:
    result = CliRunner().invoke(main, ["healthcheck", "--url", "file:///etc/passwd"])

    assert result.exit_code != 0
    assert "must use http or https" in result.output


def test_healthcheck_fails_on_http_error() -> None:
    error = HTTPError(
        "http://127.0.0.1:8080/api/v1/health/ready",
        503,
        "Service Unavailable",
        Message(),
        None,
    )
    with patch("backend.cli.urlopen", side_effect=error):
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code != 0
    assert "HTTP 503" in result.output


def test_healthcheck_fails_on_non_2xx_status() -> None:
    response = _mock_response(302, b"")
    with patch("backend.cli.urlopen", return_value=response):
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code != 0
    assert "HTTP 302" in result.output


def test_healthcheck_fails_on_invalid_json() -> None:
    response = _mock_response(200, b"<html>not json</html>")
    with patch("backend.cli.urlopen", return_value=response):
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code != 0
    assert "invalid JSON" in result.output


@pytest.mark.parametrize("body", [b'{"status": "alive"}', b'["ready"]'])
def test_healthcheck_fails_on_non_ready_payload(body: bytes) -> None:
    response = _mock_response(200, body)
    with patch("backend.cli.urlopen", return_value=response):
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code != 0
    assert "did not report ready status" in result.output


@pytest.mark.parametrize("error", [URLError("refused"), TimeoutError("timed out")])
def test_healthcheck_fails_when_unavailable(error: Exception) -> None:
    with patch("backend.cli.urlopen", side_effect=error):
        result = CliRunner().invoke(main, ["healthcheck"])

    assert result.exit_code != 0
    assert "unavailable" in result.output


def test_serve_uses_expected_defaults() -> None:
    with patch("backend.cli.uvicorn.run") as run_mock:
        result = CliRunner().invoke(main, ["serve"])

    assert result.exit_code == 0
    run_mock.assert_called_once_with(
        "backend.server:create_production_app",
        factory=True,
        host="0.0.0.0",
        port=8080,
        workers=1,
        proxy_headers=True,
        reload=False,
    )


def test_serve_reads_envvars_and_options() -> None:
    env = {
        "UVICORN_WORKERS": "3",
        "UVICORN_LIMIT_CONCURRENCY": "250",
        "UVICORN_FORWARDED_ALLOW_IPS": "127.0.0.1, 10.0.0.0/8",
        "UVICORN_RELOAD": "1",
    }
    with patch("backend.cli.uvicorn.run") as run_mock:
        result = CliRunner().invoke(
            main,
            ["serve", "--host", "127.0.0.1", "--port", "9000"],
            env=env,
        )

    assert result.exit_code == 0
    run_mock.assert_called_once_with(
        "backend.server:create_production_app",
        factory=True,
        host="127.0.0.1",
        port=9000,
        workers=3,
        proxy_headers=True,
        reload=True,
        limit_concurrency=250,
        forwarded_allow_ips="127.0.0.1,10.0.0.0/8",
    )


@pytest.mark.parametrize("value", ["*", "127.0.0.1,", "", "not-an-ip"])
def test_serve_rejects_invalid_forwarded_allow_ips(value: str) -> None:
    with patch("backend.cli.uvicorn.run") as run_mock:
        result = CliRunner().invoke(main, ["serve", "--forwarded-allow-ips", value])

    assert result.exit_code != 0
    run_mock.assert_not_called()
