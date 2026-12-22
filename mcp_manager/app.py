from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

if __package__:
    from . import __version__
    from .core import (
        DEFAULT_HOST,
        DEFAULT_PORT,
        build_stdio_config,
        find_pokuai_executable,
        local_endpoint,
        parse_cli_version,
        validate_port,
    )
else:  # PyInstaller executes this file as the application entry point.
    from core import (
        DEFAULT_HOST,
        DEFAULT_PORT,
        build_stdio_config,
        find_pokuai_executable,
        local_endpoint,
        parse_cli_version,
        validate_port,
    )
    __version__ = "0.1.0"

MCP_GUIDE_URL = "https://pokuai.online/mcp/"
CLI_INSTALL_URL = "https://pokuai.online/docs/"
TOOLS = (
    ("pokuai_get_capabilities", "Discover engine capabilities and supported options."),
    ("pokuai_create_clips", "Create SmartCut clips from a local video or supported URL."),
    ("pokuai_get_job_status", "Check job progress and completion."),
    ("pokuai_list_clips", "List clips produced by a completed job."),
    ("pokuai_preview_clip", "Preview a verified local clip."),
    ("pokuai_cancel_job", "Cancel a queued or running job."),
)


def _log_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "PokuAI" / "logs" / "mcp-manager.log"


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection((DEFAULT_HOST, port), timeout=0.25):
            return True
    except OSError:
        return False


def _logo_asset_path() -> Path:
    """Find the official PokuAI P-symbol PNG in source and PyInstaller builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets" / "pokuai-app-icon.png"
    return Path(__file__).resolve().parents[1] / "desktop" / "assets" / "pokuai-app-icon.png"


class MCPManager:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"PokuAI MCP Manager {__version__}")
        self.root.geometry("820x690")
        self.root.minsize(760, 640)
        self.root.configure(bg="#090d0a")
        self.process: subprocess.Popen | None = None
        self.log_handle = None
        self.cli_path: str | None = None
        self.cli_version = "Not detected"
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))
        self.endpoint_var = tk.StringVar(value=local_endpoint(DEFAULT_PORT))
        self.engine_var = tk.StringVar(value="Checking PokuAI CLI engine…")
        self.status_var = tk.StringVar(value="Server stopped")
        self.status_color = "#d5a84b"
        self._build_ui()
        self.port_var.trace_add("write", self._update_endpoint)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_engine()
        self.root.after(700, self._poll)

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Poku.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 9))
        style.configure("Poku.TEntry", fieldbackground="#111813", foreground="#eaf0e8")

        outer = tk.Frame(self.root, bg="#090d0a", padx=28, pady=24)
        outer.pack(fill="both", expand=True)

        # POKUAI_MCP_MANAGER_BRAND_LOGO_V1: use the existing Workbench P-symbol PNG.
        header = tk.Frame(outer, bg="#090d0a")
        header.pack(fill="x", pady=(0, 20))
        brand_row = tk.Frame(header, bg="#090d0a")
        brand_row.pack(fill="x")
        logo_path = _logo_asset_path()
        self.logo_image = None
        if logo_path.is_file():
            try:
                logo = tk.PhotoImage(file=str(logo_path))
                scale = max(1, (max(logo.width(), logo.height()) + 47) // 48)
                if scale > 1:
                    logo = logo.subsample(scale, scale)
                self.logo_image = logo  # Keep a reference so Tk does not discard the image.
                tk.Label(brand_row, image=self.logo_image, bg="#090d0a").pack(side="left", padx=(0, 12))
                self.root.iconphoto(True, self.logo_image)
            except tk.TclError:
                self.logo_image = None
        brand_titles = tk.Frame(brand_row, bg="#090d0a")
        brand_titles.pack(side="left", fill="x", expand=True)
        tk.Label(brand_titles, text="POKUAI", bg="#090d0a", fg="#c9f36b",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(brand_titles, text="MCP MANAGER", bg="#090d0a", fg="#eaf0e8",
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", pady=(5, 2))
        tk.Label(header, text="Manage your local PokuAI server. No Desktop Workbench required.",
                 bg="#090d0a", fg="#9ca79d", font=("Segoe UI", 10)).pack(anchor="w", pady=(8, 0))

        engine = tk.Frame(outer, bg="#111813", highlightbackground="#334139", highlightthickness=1,
                          padx=16, pady=14)
        engine.pack(fill="x", pady=(0, 15))
        tk.Label(engine, text="POKUAI CLI ENGINE", bg="#111813", fg="#718076",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(engine, textvariable=self.engine_var, bg="#111813", fg="#eaf0e8",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(7, 0))
        engine_actions = tk.Frame(engine, bg="#111813")
        engine_actions.pack(fill="x", pady=(10, 0))
        ttk.Button(engine_actions, text="Refresh engine", command=self.refresh_engine).pack(side="left")
        ttk.Button(engine_actions, text="Install CLI guide", command=lambda: webbrowser.open(CLI_INSTALL_URL)).pack(side="left", padx=8)

        server = tk.Frame(outer, bg="#111813", highlightbackground="#334139", highlightthickness=1,
                          padx=18, pady=16)
        server.pack(fill="x", pady=(0, 15))
        title_row = tk.Frame(server, bg="#111813")
        title_row.pack(fill="x")
        tk.Label(title_row, text="LOCAL MCP SERVER", bg="#111813", fg="#eaf0e8",
                 font=("Segoe UI", 12, "bold")).pack(side="left")
        self.status_badge = tk.Label(title_row, textvariable=self.status_var, bg="#2b2415", fg=self.status_color,
                                     font=("Segoe UI", 9, "bold"), padx=10, pady=5)
        self.status_badge.pack(side="right")

        row = tk.Frame(server, bg="#111813")
        row.pack(fill="x", pady=(18, 8))
        tk.Label(row, text="HOST", bg="#111813", fg="#718076", font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Label(row, text=DEFAULT_HOST, bg="#111813", fg="#eaf0e8", font=("Consolas", 10)).pack(side="left", padx=(12, 28))
        tk.Label(row, text="PORT", bg="#111813", fg="#718076", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.port_entry = ttk.Entry(row, textvariable=self.port_var, width=9, style="Poku.TEntry")
        self.port_entry.pack(side="left", padx=10)

        tk.Label(server, text="LOCAL MCP URL", bg="#111813", fg="#718076",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(12, 6))
        urlrow = tk.Frame(server, bg="#111813")
        urlrow.pack(fill="x")
        self.url_entry = ttk.Entry(urlrow, textvariable=self.endpoint_var, state="readonly", style="Poku.TEntry")
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=5)
        ttk.Button(urlrow, text="Copy URL", command=self.copy_url).pack(side="left", padx=(10, 0))

        actions = tk.Frame(server, bg="#111813")
        actions.pack(fill="x", pady=(16, 0))
        self.start_button = tk.Button(actions, text="START LOCAL SERVER", command=self.start_server,
                                      bg="#c9f36b", fg="#10170d", activebackground="#d8ff80",
                                      relief="flat", padx=18, pady=11, font=("Segoe UI", 9, "bold"))
        self.start_button.pack(side="left")
        self.stop_button = tk.Button(actions, text="STOP SERVER", command=self.stop_server,
                                     bg="#26332b", fg="#eaf0e8", activebackground="#39483d",
                                     relief="flat", padx=18, pady=11, font=("Segoe UI", 9, "bold"), state="disabled")
        self.stop_button.pack(side="left", padx=9)
        ttk.Button(actions, text="Copy Claude STDIO config", command=self.copy_stdio).pack(side="right")

        tools = tk.Frame(outer, bg="#111813", highlightbackground="#334139", highlightthickness=1,
                         padx=16, pady=13)
        tools.pack(fill="both", expand=True, pady=(0, 15))
        tk.Label(tools, text="AVAILABLE POKUAI MCP TOOLS", bg="#111813", fg="#eaf0e8",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 10))
        list_frame = tk.Frame(tools, bg="#111813")
        list_frame.pack(fill="both", expand=True)
        for name, description in TOOLS:
            item = tk.Frame(list_frame, bg="#17221b", padx=10, pady=7)
            item.pack(fill="x", pady=3)
            tk.Label(item, text=name, bg="#17221b", fg="#c9f36b",
                     font=("Consolas", 9, "bold"), width=28, anchor="w").pack(side="left")
            tk.Label(item, text=description, bg="#17221b", fg="#aeb9ae",
                     font=("Segoe UI", 8), anchor="w").pack(side="left", fill="x", expand=True, padx=(8, 0))

        footer = tk.Frame(outer, bg="#090d0a")
        footer.pack(fill="x")
        tk.Label(footer, text="LOCAL ONLY · BOUND TO 127.0.0.1 · YOUR VIDEO FILES STAY ON THIS COMPUTER",
                 bg="#090d0a", fg="#7ce2cd", font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Button(footer, text="MCP GUIDE ↗", command=lambda: webbrowser.open(MCP_GUIDE_URL),
                  bg="#090d0a", fg="#c9f36b", activebackground="#090d0a", activeforeground="#ffffff",
                  relief="flat", font=("Segoe UI", 8, "bold")).pack(side="right")
        self.message_label = tk.Label(outer, text="The Whisper model is downloaded only when the first clip job needs it, then cached for reuse.",
                                      bg="#090d0a", fg="#718076", font=("Segoe UI", 8), anchor="w")
        self.message_label.pack(fill="x", pady=(8, 0))

    def _update_endpoint(self, *_):
        try:
            self.endpoint_var.set(local_endpoint(self.port_var.get()))
        except ValueError:
            self.endpoint_var.set("Enter a valid port (1024–65535)")

    def refresh_engine(self):
        self.cli_path = find_pokuai_executable()
        self.cli_version = "Not detected"
        if not self.cli_path:
            self.engine_var.set("PokuAI CLI not found. Install the CLI engine first; Workbench is not required.")
            self.start_button.configure(state="disabled")
            return
        try:
            result = subprocess.run([self.cli_path, "--version"], capture_output=True, text=True,
                                    timeout=8, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            output = (result.stdout or "") + "\n" + (result.stderr or "")
            version = parse_cli_version(output)
            self.cli_version = ".".join(map(str, version)) if version else "Unknown"
            if result.returncode != 0 or version is None or version < (0, 2, 5):
                self.engine_var.set(f"Found {self.cli_path}, but MCP requires PokuAI CLI 0.2.5 or newer.")
                self.start_button.configure(state="disabled")
                return
            self.engine_var.set(f"PokuAI CLI {self.cli_version} detected · {self.cli_path}")
            self.start_button.configure(state="normal")
        except (OSError, subprocess.SubprocessError) as exc:
            self.engine_var.set(f"Could not check PokuAI CLI: {exc}")
            self.start_button.configure(state="disabled")

    def _get_port(self) -> int:
        return validate_port(self.port_var.get())

    def start_server(self):
        if self.process and self.process.poll() is None:
            return
        if not self.cli_path:
            messagebox.showerror("PokuAI CLI required", "Install the PokuAI CLI engine first. The Workbench is not required.")
            return
        try:
            port = self._get_port()
        except ValueError as exc:
            messagebox.showerror("Invalid port", str(exc))
            return
        help_result = subprocess.run([self.cli_path, "mcp", "serve", "--help"], capture_output=True,
                                     text=True, timeout=10, check=False,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if help_result.returncode != 0:
            detail = (help_result.stderr or help_result.stdout or "MCP server command is unavailable.").strip()
            messagebox.showerror("MCP command unavailable", detail[-1500:])
            self.refresh_engine()
            return
        if _port_open(port):
            messagebox.showerror("Port already in use", f"127.0.0.1:{port} is already in use. Choose another port or stop the other service.")
            return
        log_path = _log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_handle = log_path.open("a", encoding="utf-8", errors="replace")
        self.log_handle.write(f"\n[{datetime.now().isoformat(timespec='seconds')}] Starting local MCP server on 127.0.0.1:{port}\n")
        self.log_handle.flush()
        env = os.environ.copy()
        env["POKUAI_NO_BANNER"] = "1"
        command = [self.cli_path, "mcp", "serve", "--transport", "streamable-http",
                   "--host", DEFAULT_HOST, "--port", str(port)]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        try:
            self.process = subprocess.Popen(command, cwd=str(Path.home()), env=env,
                                            stdin=subprocess.DEVNULL, stdout=self.log_handle,
                                            stderr=subprocess.STDOUT, creationflags=flags,
                                            close_fds=True)
        except OSError as exc:
            self.log_handle.close()
            self.log_handle = None
            self.process = None
            messagebox.showerror("Could not start MCP server", str(exc))
            return
        self.status_var.set("Starting…")
        self.status_color = "#e6c46b"
        self.status_badge.configure(bg="#2b2415", fg=self.status_color)
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.port_entry.configure(state="disabled")
        self._poll()

    def stop_server(self, quiet: bool = False):
        process = self.process
        if process and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
        self.process = None
        if self.log_handle:
            try:
                self.log_handle.flush()
                self.log_handle.close()
            except OSError:
                pass
            self.log_handle = None
        self.status_var.set("Server stopped")
        self.status_color = "#d5a84b"
        self.status_badge.configure(bg="#2b2415", fg=self.status_color)
        self.start_button.configure(state="normal" if self.cli_path else "disabled")
        self.stop_button.configure(state="disabled")
        self.port_entry.configure(state="normal")
        if not quiet:
            self.message_label.configure(text="Local MCP server stopped.")

    def _poll(self):
        if not self.root.winfo_exists():
            return
        if self.process and self.process.poll() is not None:
            code = self.process.returncode
            self.stop_server(quiet=True)
            self.message_label.configure(text=f"MCP server exited with code {code}. Check the log in %LOCALAPPDATA%\\PokuAI\\logs.")
        elif self.process:
            try:
                port = self._get_port()
            except ValueError:
                port = DEFAULT_PORT
            if _port_open(port):
                self.status_var.set("Running · local only")
                self.status_color = "#c9f36b"
                self.status_badge.configure(bg="#1c2b1e", fg=self.status_color)
                self.message_label.configure(text=f"Connected locally. MCP clients on this computer can use {local_endpoint(port)}")
            else:
                self.status_var.set("Starting…")
            self.root.after(800, self._poll)

    def copy_url(self):
        try:
            value = local_endpoint(self.port_var.get())
        except ValueError as exc:
            messagebox.showerror("Invalid port", str(exc))
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.message_label.configure(text="MCP URL copied. The server must be running while your client uses it.")

    def copy_stdio(self):
        if not self.cli_path:
            messagebox.showerror("PokuAI CLI required", "Install the PokuAI CLI engine first.")
            return
        config = build_stdio_config(self.cli_path)
        self.root.clipboard_clear()
        self.root.clipboard_append(config)
        self.message_label.configure(text="Claude-compatible STDIO configuration copied to clipboard.")

    def close(self):
        self.stop_server(quiet=True)
        self.root.destroy()


def main() -> int:
    if "--self-test" in sys.argv:
        # PyInstaller --windowed executables may not expose stdout/stderr.
        # Use the process exit code as the self-test result instead of print().
        return 0
    if sys.platform != "win32":
        print("PokuAI MCP Manager is a Windows-only companion application.", file=sys.stderr)
        return 2
    # Load Tk only when the Windows GUI is actually launched.
    # The packaged --self-test must work without a display or Tk installation.
    global tk, messagebox, ttk
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()

    MCPManager(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
