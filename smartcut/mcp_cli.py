from __future__ import annotations

import argparse
import hmac
import ipaddress
import json
import os
import sys


class _RemoteBearerGate:
    """Require the configured bearer token for remote MCP routes; media uses expiring clip tickets."""
    def __init__(self, app, token: str):
        self.app = app
        self.expected = f"Bearer {token}".encode("utf-8")
    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and not scope.get("path", "").startswith("/media/"):
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            supplied = headers.get(b"authorization", b"")
            if not hmac.compare_digest(supplied, self.expected):
                body = b"Unauthorized"
                await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"text/plain; charset=utf-8"), (b"cache-control", b"no-store"), (b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pokuai mcp",
        description="Connect local AI clients to the PokuAI video engine.",
    )
    commands = parser.add_subparsers(dest="command")
    serve = commands.add_parser("serve", help="Start the PokuAI MCP server.")
    serve.add_argument(
        "--transport", choices=("stdio", "streamable-http"), default="stdio",
        help="stdio for local MCP clients; streamable-http for clients on this computer.",
    )
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--preview-host", default="127.0.0.1", help="Loopback host for STDIO preview streaming.")
    serve.add_argument("--preview-port", type=int, default=8766, help="Loopback port for STDIO preview streaming.")
    commands.add_parser("config", help="Print a Claude Desktop-compatible STDIO configuration.")
    return parser


def _print_config() -> int:
    if getattr(sys, "frozen", False):
        command = sys.executable
        args = ["mcp", "serve", "--transport", "stdio"]
    else:
        command = sys.executable
        args = ["-m", "smartcut.cli", "mcp", "serve", "--transport", "stdio"]
    payload = {
        "mcpServers": {
            "pokuai": {
                "command": command,
                "args": args,
            }
        }
    }
    print(json.dumps(payload, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "config":
        return _print_config()
    if args.command != "serve":
        parser.print_help()
        return 0

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        address = ipaddress.ip_address(args.host)
    except ValueError:
        if args.host != "localhost":
            parser.error("MCP HTTP is local-only in this release; use 127.0.0.1, ::1 or localhost.")
    else:
        if not address.is_loopback:
            parser.error("MCP HTTP is local-only in this release; public network binding is disabled.")

    try:
        from .mcp_server import create_server
        if args.transport == "stdio":
            # STDIO MCP has no HTTP route, so serve video bytes on a separate loopback port.
            from .mcp_preview import start_local_preview_server
            preview_base = os.getenv("POKUAI_PREVIEW_BASE_URL", "").strip()
            local_preview_base = start_local_preview_server(args.preview_host, args.preview_port)
            preview_base = preview_base or local_preview_base
        else:
            # Streamable HTTP exposes /media/{token} on the same port as /mcp.
            preview_base = os.getenv("POKUAI_PREVIEW_BASE_URL", "").strip()
            preview_base = preview_base or f"http://127.0.0.1:{args.port}"
        server = create_server(preview_base_url=preview_base)
    except ImportError as exc:
        print(
            "PokuAI MCP dependencies are not installed. Update/reinstall PokuAI "
            "with its official package before starting MCP.\n" + str(exc),
            file=sys.stderr,
        )
        return 2
    except Exception as exc:
        print(f"PokuAI MCP preview/server startup failed: {exc}", file=sys.stderr)
        return 2

    if args.transport == "stdio":
        # STDIO is the MCP protocol stream. Do not print a banner or status text.
        server.run()
    else:
        display_host = f"[{args.host}]" if ":" in args.host else args.host
        print(
            f"PokuAI MCP listening locally at http://{display_host}:{args.port}/mcp",
            file=sys.stderr,
            flush=True,
        )
        allowed_hosts = [item.strip() for item in os.getenv("POKUAI_MCP_ALLOWED_HOSTS", "").split(",") if item.strip()]
        allowed_origins = [item.strip() for item in os.getenv("POKUAI_MCP_ALLOWED_ORIGINS", "").split(",") if item.strip()]
        if allowed_hosts:
            # Public/tunnel mode is opt-in and refuses to start without an API key.
            api_token = os.getenv("POKUAI_MCP_API_TOKEN", "").strip()
            if len(api_token) < 32:
                print("Remote MCP mode requires POKUAI_MCP_API_TOKEN with at least 32 characters.", file=sys.stderr)
                return 2
            from mcp.server.transport_security import TransportSecuritySettings
            transport_security = TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=allowed_hosts,
                allowed_origins=allowed_origins,
            )
            import uvicorn
            app = server.streamable_http_app(transport_security=transport_security, host=args.host)
            app.add_middleware(_RemoteBearerGate, token=api_token)
            uvicorn.run(app, host=args.host, port=args.port, log_config=None, access_log=False)
        else:
            # Local-only mode keeps the SDK's default DNS-rebinding protection.
            server.run(transport="streamable-http", host=args.host, port=args.port)
    return 0
