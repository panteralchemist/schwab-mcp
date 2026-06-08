from __future__ import annotations

from click.testing import CliRunner
from typing import Any

from schwab_mcp import cli
from schwab_mcp.approvals import NoOpApprovalManager


class FakeAsyncClient:
    def token_age(self) -> int:
        return 0

    async def close_async_session(self) -> None:
        return None


def _patch_common(monkeypatch, captured: dict[str, Any]) -> None:
    monkeypatch.setattr(cli, "AsyncClient", FakeAsyncClient)

    def fake_easy_client(**_kwargs):
        captured["easy_client_called"] = True
        captured["easy_client_kwargs"] = _kwargs
        return FakeAsyncClient()

    monkeypatch.setattr(cli.schwab_auth, "easy_client", fake_easy_client)

    class FakeServer:
        def __init__(
            self,
            name,
            client,
            approval_manager,
            *,
            allow_write,
            enable_technical_tools=True,
            use_json=False,
        ):
            captured["server_name"] = name
            captured["server_client"] = client
            captured["approval_manager"] = approval_manager
            captured["allow_write"] = allow_write
            captured["enable_technical_tools"] = enable_technical_tools
            captured["use_json"] = use_json

        async def run(self):
            captured["run_called"] = True

    monkeypatch.setattr(cli, "SchwabMCPServer", FakeServer)
    monkeypatch.setattr(
        cli.anyio,
        "run",
        lambda func, backend="asyncio": captured.setdefault("anyio_backend", backend),
    )


def test_server_is_always_read_only(monkeypatch):
    """schwab-mcp readonly-fork: allow_write must always be False."""
    captured: dict[str, Any] = {}
    _patch_common(monkeypatch, captured)

    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "server",
            "--client-id",
            "client",
            "--client-secret",
            "secret",
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert captured["allow_write"] is False
    assert isinstance(captured["approval_manager"], NoOpApprovalManager)
    assert captured["easy_client_kwargs"]["max_token_age"] == cli.TOKEN_MAX_AGE_SECONDS
    assert captured["use_json"] is False


def test_server_rejects_jesus_take_the_wheel_flag(monkeypatch):
    """The bypass flag was deleted; passing it must fail at the CLI parse level."""
    captured: dict[str, Any] = {}
    _patch_common(monkeypatch, captured)

    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "server",
            "--client-id",
            "client",
            "--client-secret",
            "secret",
            "--jesus-take-the-wheel",
        ],
    )

    # Click exits non-zero on unknown options; allow_write should never have been set.
    assert result.exit_code != 0
    assert "no such option" in result.output.lower() or "unrecognized" in result.output.lower()
    assert "allow_write" not in captured


def test_server_rejects_discord_flags(monkeypatch):
    """Discord flags were deleted; passing them must fail at the CLI parse level."""
    captured: dict[str, Any] = {}
    _patch_common(monkeypatch, captured)

    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "server",
            "--client-id",
            "client",
            "--client-secret",
            "secret",
            "--discord-token",
            "token",
            "--discord-channel-id",
            "123",
            "--discord-approver",
            "456",
        ],
    )

    assert result.exit_code != 0
    assert "no such option" in result.output.lower() or "unrecognized" in result.output.lower()
    assert "allow_write" not in captured


def test_server_json_flag_enables_json_output(monkeypatch):
    captured: dict[str, Any] = {}
    _patch_common(monkeypatch, captured)

    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "server",
            "--client-id",
            "client",
            "--client-secret",
            "secret",
            "--json",
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert captured["use_json"] is True
