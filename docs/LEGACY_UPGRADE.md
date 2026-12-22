# One-time upgrade for existing PokuAI CLI installations

This guide covers the transition to **PokuAI CLI 0.2.6**. It does not apply to PokuAI Desktop Workbench.

## Which existing version needs a manual step?

- **CLI 0.2.3:** its built-in manifest is `https://pokuai.online/releases/latest.json`, and its older validator accepts only a wheel on that same host. Starting with the official 0.2.6 Pages deployment, the manifest and verified wheel are both served from `pokuai.online`. After that deployment succeeds, v0.2.3 users can run `pokuai update-check` and `pokuai update` normally; they do not need to reinstall first.
- **CLI 0.2.5:** its built-in manifest is `https://pokujopo.github.io/pokuai/releases/latest.json`. The new canonical feed serves the wheel from `pokuai.online`, so v0.2.5 cannot validate that host change. It needs the one-time installer transition below to 0.2.6. The same installer steps are also a fallback for v0.2.3 users whose manifest has been custom-configured or who still see a validation error after the 0.2.6 Pages deployment.

**Wait until the official `v0.2.6` GitHub Release and its following Pages deployment are complete before running these commands.** They clone that exact release tag, not an untagged development checkout.

## Windows — PowerShell

Open PowerShell and run:

```powershell
$ErrorActionPreference = "Stop"
$upgradeDir = Join-Path $env:TEMP ("pokuai-upgrade-" + [guid]::NewGuid().ToString("N"))
git clone --depth 1 --branch v0.2.6 https://github.com/pokujopo/pokuai.git $upgradeDir
if ($LASTEXITCODE -ne 0) { throw "Could not download the official PokuAI 0.2.6 installer source." }
Push-Location $upgradeDir
try {
    Set-ExecutionPolicy -Scope Process Bypass -Force
    .\install.ps1
}
finally {
    Pop-Location
    if (Test-Path -LiteralPath $upgradeDir) { Remove-Item -LiteralPath $upgradeDir -Recurse -Force }
}
pokuai --version
pokuai update-check
```

The Windows installer reuses `%LOCALAPPDATA%\PokuAI\venv` when it exists and preserves `%APPDATA%\PokuAI\.env`. It does not remove job workspaces or rendered video files.

## Linux — Ubuntu / Debian / WSL

Run in Bash:

```bash
(
  set -euo pipefail
  upgrade_dir="$(mktemp -d)"
  trap 'rm -rf "$upgrade_dir"' EXIT
  git clone --depth 1 --branch v0.2.6 https://github.com/pokujopo/pokuai.git "$upgrade_dir/pokuai"
  cd "$upgrade_dir/pokuai"
  chmod +x install.sh
  ./install.sh
  pokuai --version
  pokuai update-check
)
```

The installer reuses `$POKUAI_HOME/venv` (default `~/.local/share/pokuai/venv`) when present. It creates the user `.env` only when it does not already exist, preserving `${POKUAI_CONFIG_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/pokuai}/.env`. It does not delete the job workspace or generated output directories.

## What is preserved

- Your user `.env` configuration and API-key settings.
- The existing PokuAI virtual environment path, which the installer reuses and updates in place.
- Job history, local source videos, rendered clips and output folders; this upgrade does not run a cleanup operation on them.

Do not uninstall PokuAI or manually delete `PokuAI`, `.config/pokuai`, `.local/share/pokuai`, or `%APPDATA%\PokuAI` folders as part of this upgrade.

## After the one-time upgrade

Confirm that `pokuai --version` reports `0.2.6` and `pokuai update-check` can reach the canonical manifest. Future stable CLI releases publish both `latest.json` and the verified wheel under `pokuai.online`, so the normal command works:

```text
pokuai update
```

Editable developer checkouts are different: update the source checkout deliberately and do not run the self-updater against an editable installation. Desktop Workbench uses its separate `workbench-v*` release process.
