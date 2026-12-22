# PokuAI MCP Manager for Windows

PokuAI MCP Manager is a lightweight Windows GUI for starting and stopping the local PokuAI MCP server, copying its local endpoint, and copying a Claude-compatible STDIO configuration. It is a companion to the PokuAI CLI engine, **not** a video editor and **not** the Desktop Workbench.

## Requirements

- Windows 10/11 x64.
- PokuAI CLI 0.2.5 or newer installed and working (`pokuai doctor`).
- FFmpeg/FFprobe and the dependencies required by the CLI engine.
- No Desktop Workbench, Node.js, or a separate Python installation is required by the MCP Manager executable itself.

The manager executable is a small Windows-only controller. It does not bundle or replace the PokuAI processing engine. Install the CLI engine first using the official [CLI installation guide](https://pokuai.online/docs/).

## Start a local server

1. Download `PokuAI-MCP-Manager-0.1.0-windows-x64.exe` from the [MCP Manager release](https://github.com/pokujopo/pokuai/releases/tag/mcp-manager-v0.1.0).
2. Run the executable. It searches the PATH and the standard `%LOCALAPPDATA%\PokuAI\venv` location for `pokuai.exe`.
3. Confirm that the detected CLI version is 0.2.5 or newer.
4. Keep host `127.0.0.1`; choose a free port (default `8765`).
5. Select **Start local server**.
6. Copy the endpoint shown in the GUI: `http://127.0.0.1:8765/mcp`.
7. Keep the manager open while your MCP client is connected. Closing the manager stops the server.

The server binds only to loopback. Other computers on the LAN or public internet cannot connect through this manager. Do not change the bind address to `0.0.0.0` or expose this endpoint through a router/tunnel.

## Connect an MCP client

- Clients supporting local Streamable HTTP: paste the URL copied by the manager.
- Claude Desktop using STDIO: select **Copy Claude STDIO config**, then merge the copied `mcpServers.pokuai` object into Claude's private `claude_desktop_config.json`. Restart Claude Desktop after saving it.
- ChatGPT Desktop or another MCP client: follow the client-specific steps in the [PokuAI MCP guide](https://pokuai.online/mcp/).

The STDIO configuration starts its own PokuAI process. It is independent of the HTTP server status shown by the manager.

## What the manager does not do

- It does not contain the SmartCut processing engine.
- It does not edit or render videos itself.
- It does not replace PokuAI CLI or Workbench.
- It does not expose the server to the LAN or internet.

For video editing with a full desktop interface, use Workbench. For terminal use or local MCP processing, install the CLI engine. Use this manager only when you want a small Windows GUI to manage the local MCP endpoint.

## Model download

The Faster-Whisper model is not included in the reduced Workbench installer. PokuAI downloads the selected model lazily when the first transcription job needs it and reuses the local cache afterwards. That first job therefore needs internet access; later jobs can reuse the cached model.
