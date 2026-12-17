# PokuAI installation

PokuAI has two installation paths. Choose the one that matches how you want to work:

- **Desktop Workbench:** install a ready-to-run Windows or Linux application. It bundles the Python SmartCut engine, media tools, and Faster-Whisper Small model. You do not need to install Python, Node.js, or FFmpeg separately for the packaged Workbench.
- **CLI:** install the Python command-line tool into a dedicated environment. This path is intended for terminal users and developers; it downloads the selected Whisper model on first use.

## Desktop Workbench 0.1.4

Download the installer from the [PokuAI GitHub Releases page](https://github.com/pokujopo/pokuai/releases) after the matching Workbench release is published.

| Platform | File | Install/run |
|---|---|---|
| Windows x64 | `PokuAI-0.1.4-x64.exe` | Run the installer and follow its prompts. |
| Linux x64 | `PokuAI-0.1.4-amd64.deb` | `sudo apt install ./PokuAI-0.1.4-amd64.deb` |
| Linux x64 | `PokuAI-0.1.4-x86_64.AppImage` | `chmod +x PokuAI-0.1.4-x86_64.AppImage && ./PokuAI-0.1.4-x86_64.AppImage` |

The release page, not this filename list, determines which files are currently available to download. See [Desktop Workbench Guide](docs/DESKTOP_WORKBENCH.md).

## CLI quick checks

- Linux: `./install.sh`
- Windows PowerShell: `Set-ExecutionPolicy -Scope Process Bypass -Force; .\install.ps1`
- Verify: `pokuai --version` and `pokuai doctor`

Run SmartCut with `pokuai smartcut VIDEO`. Add optional framing overrides such as `--facetrace`, `--blur`, `--clean-canvas`, `--split-screen`, or `--podcast-cinematic` when needed. See [CLI Installation](docs/INSTALLATION.md), [CLI User Guide](docs/USER_GUIDE.md), and [Configuration Reference](docs/CONFIGURATION.md).
