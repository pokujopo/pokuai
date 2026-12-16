# PokuAI installation

The maintained, complete installation guide is in [`docs/INSTALLATION.md`](docs/INSTALLATION.md).

Quick checks:

- Linux: `./install.sh`
- Windows PowerShell: `Set-ExecutionPolicy -Scope Process Bypass -Force; .\install.ps1`
- Verify: `pokuai --version` and `pokuai doctor`

Run SmartCut with `pokuai smartcut VIDEO`. Add optional framing overrides such as `--facetrace`, `--blur`, `--clean-canvas`, `--split-screen`, or `--podcast-cinematic` when needed. No framing flag means the default engine behavior is used.

Read the [User Guide](docs/USER_GUIDE.md) for SmartCut commands and the [Configuration Reference](docs/CONFIGURATION.md) for `.env` settings.
