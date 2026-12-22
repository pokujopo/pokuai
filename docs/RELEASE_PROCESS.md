# Repository, CI, and release process

PokuAI has separate release paths for the Python CLI package and the Electron Workbench installers. Keep their version numbers and release tags distinct.

## 1. Repository and versioning

- Repository: https://github.com/pokujopo/pokuai
- Default branch: `main`
- Python CLI/package version: `[project].version` in `pyproject.toml`
- Desktop Workbench version: `version` in `desktop/package.json`
- Workbench installer workflow: `.github/workflows/workbench-release.yml`
- Main CI workflow: `.github/workflows/ci.yml`

The Python project and Desktop Workbench versions are independent. For the tested build discussed in this documentation, the Workbench package version is `0.1.4`; the Python package version must be read separately from `pyproject.toml`. Do not change or synchronize one version merely because the other changes.

A version in a local checkout does not prove that a release has been published. The GitHub Releases page and successful Actions run are authoritative.

## 2. Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main`, pull requests, and manual dispatch. It tests Ubuntu and Windows using Python 3.13, installs FFmpeg and the package, compiles Python modules, checks dependencies, runs the configured unittest suite, checks CLI help/version, and runs `pokuai doctor`.

CI evidence does not replace native testing of each supported computer, CPU, codec, or video. For SmartCut framing changes, test real local media and inspect the rendered output.

## 3. Workbench installer workflow

`.github/workflows/workbench-release.yml` builds the bundled Python engine and Electron application on a matrix:

| Runner | Output |
|---|---|
| `ubuntu-latest` | Linux x64 AppImage and Debian `.deb` |
| `windows-latest` | Windows x64 NSIS `.exe` installer |

The workflow installs Python, FFmpeg, Deno, PyInstaller, engine dependencies, and Electron dependencies. It runs `scripts/build_engine.py`, then packages `desktop/` with electron-builder. The bundled engine includes the Faster-Whisper Small model and media tools required by the packaged app.

### Workflow dispatch versus publishing a Release

- **Manual `workflow_dispatch`:** builds the platform installers and uploads them as GitHub Actions artifacts. It does not publish a GitHub Release by itself.
- **Tag push matching `workbench-v*`:** runs the same build matrix and then runs the release job, which creates/updates the matching GitHub Release and attaches the downloaded installer artifacts.

The Workbench 0.1.4 tag format is `workbench-v0.1.4`. Do not use `v0.1.4` for this workflow unless its trigger is deliberately changed.

### Workbench release sequence

1. Complete Windows and Linux local tests for the exact source revision.
2. Update `desktop/package.json` version and Workbench release notes when preparing a new version. Do not change `pyproject.toml` unless the CLI package is also being released.
3. Review `.gitignore` and `git status`; do not stage `desktop/dist/`, `desktop/node_modules/`, `engine-dist/`, local caches, backups, private media, or secrets.
4. Run `git diff --check`, relevant Python tests, and platform-specific installer tests.
5. Commit and push source code to `main`.
6. After the source commit is on GitHub and the branch is in the intended state, create and push the matching Workbench tag:

   ```bash
   git tag workbench-v0.1.4
   git push origin workbench-v0.1.4
   ```

7. Watch the **PokuAI Workbench Installers** Actions run. Confirm both Linux packages and the Windows installer were generated.
8. Open the GitHub Release created for `workbench-v0.1.4`. Verify the filenames, sizes, and successful downloads before announcing the release.

Do not push a tag until the source commit, `desktop/package.json` version, and intended release notes are correct. Do not reuse a published tag for a different build.

## 4. Workbench artifacts and file sizes

Expected 0.1.4 asset names:

- `PokuAI-0.1.4-x64.exe`
- `PokuAI-0.1.4-x86_64.AppImage`
- `PokuAI-0.1.4-amd64.deb`

Installers are large because they contain the packaged Python/ML engine, media binaries, and Faster-Whisper Small model. Do not add generated installers, `linux-unpacked`, `engine-dist`, or `desktop/dist` to ordinary Git commits. The Workbench Actions workflow builds platform binaries on GitHub-hosted runners, so developers do not need to push local installer files to the repository.

ZIP-wrapping an already-compressed AppImage or XZ-compressed DEB is not expected to reduce download size materially. A future Lite package that downloads the model separately would require a separate implementation and complete retesting; it is not part of Workbench 0.1.4.

## 5. CLI package release and updater

The Python CLI release is separate from Workbench. Its version comes from `pyproject.toml`; its wheel, checksum, release notes, and Pages update manifest must all refer to the same CLI package build. Follow the existing Python release workflow and verify its actual trigger and outputs before creating a CLI tag. Do not assume the Workbench `workbench-v*` tag publishes the Python wheel.

The public static website is published through GitHub Pages:

- Website: https://pokujopo.github.io/pokuai/
- CLI update manifest: https://pokujopo.github.io/pokuai/releases/latest.json
- CLI wheel: an asset attached to the corresponding official `pokujopo/pokuai` GitHub Release.

The updater validates HTTPS, version metadata, the permitted official wheel URL, the `.whl` filename, and SHA-256 before installation. `pokuai update` updates the CLI package; it does not update the Workbench desktop app.

After a Pages deployment, verify:

```bash
curl -fsS https://pokujopo.github.io/pokuai/
curl -fsS https://pokujopo.github.io/pokuai/releases/latest.json
```

Confirm the manifest version, wheel URL, and SHA-256 match the actual CLI release asset. Do not announce a CLI update until both manifest and wheel are verified.

## 6. Website source files

| Path | Purpose |
|---|---|
| `site/index.html` | Main landing page |
| `site/assets/css/pokuai.css` | Website styles and responsive layout |
| `site/releases/index.html` | Releases page |
| `site/assets/brand/pokuai-mark.svg` | PokuAI brand mark |
| `site/favicon.svg` | Browser tab icon |

The Pages workflow publishes site changes from the repository. Documentation diagrams are under `docs/assets/`. Video design templates are separate files under `smartcut/assets/templates/`.

## 7. Release testing checklist

Before a Workbench tag:

- [ ] Windows installer installs, launches, and passes local video regression tests.
- [ ] YouTube URL flow is tested with an accessible sample URL; clip maximum and chronological order are checked.
- [ ] Clip duration, aspect ratio, framing style, caption template, captions toggle, and watermark toggle are checked.
- [ ] Gemini key can be saved and reused, and the app still works without a key.
- [ ] Website control opens the system browser.
- [ ] Linux AppImage launches and completes a local SmartCut smoke test.
- [ ] Linux DEB installs, launches, and completes a local SmartCut smoke test.
- [ ] Bundled engine doctor passes on each tested platform.
- [ ] Installer filenames, version, architecture, and icons are correct.
- [ ] No installer, unpacked build, model cache, secret, or user media is staged in Git.

Before any push:

- [ ] Confirm `.env` and all secrets are ignored.
- [ ] Confirm `.env.example` contains placeholders only.
- [ ] Confirm `work/`, `outputs/`, local caches, build directories, and backups are not staged.
- [ ] Keep the packaged MediaPipe model under `smartcut/models/` when it is required package data.
- [ ] Run relevant tests and `git diff --check`.
- [ ] Inspect `git status --short` and the staged diff before committing.

## 8. Current release status

Documentation describes the source and packaging workflow; it does not create a tag or publish a release. Confirm the repository's Releases page and Actions runs for the authoritative published status.


## 9. Python CLI v0.2.5 release checklist

The CLI release is independent of the Desktop Workbench version. For this release, keep `pyproject.toml`, `smartcut.__version__`, CLI source-checkout fallback and `smartcut/update_service.py` User-Agent aligned at `0.2.5`.

1. Run the complete pytest suite, compile check, `pip check`, CLI help/version and MCP `serve --help`.
2. Test STDIO and Streamable HTTP initialize/tool discovery. Confirm both transports expose the same six MCP tools.
3. Test a real local source and, where available, a real YouTube source. Inspect the MP4, captions, FaceTrace framing and inline preview in supported clients.
4. Verify update-manifest tests, the wheel filename/version check and the update-check CLI behavior.
5. Build the wheel and inspect its `METADATA` version and license. Generate `SHA256SUMS.txt` from the exact wheel.
6. Commit the intended source and documentation files to `main`. Do not stage `work/`, `outputs/`, `build/`, `dist/`, `engine-dist/`, `desktop/node_modules/`, `desktop/dist/`, Android build caches, backups, patch scripts or user media.
7. Confirm CI succeeds on Windows and Ubuntu. Only then create and push the CLI tag `v0.2.5`.
8. Confirm the release workflow publishes exactly one matching wheel and `SHA256SUMS.txt`.
9. Confirm the Pages workflow publishes `releases/latest.json` with the same version, official wheel URL and SHA-256. Test `pokuai update-check` against the live manifest after Pages deployment.

The updater uses HTTPS and validates the official release URL, the wheel filename/version and SHA-256 before installing. This is checksum verification, not a detached cryptographic signature. The CLI updater does not update the separate Workbench application.


## CLI updater origin compatibility

<!-- POKUAI_LEGACY_UPDATE_COMPAT_V1 -->
Starting with CLI 0.2.6, `.github/workflows/pages.yml` downloads and verifies the wheel from the tagged GitHub Release, copies that exact wheel to `site/releases/wheels/`, verifies the copied SHA-256 again, and writes `latest.json` with a `https://pokuai.online/releases/wheels/...whl` URL. Keep the manifest and wheel on the same `pokuai.online` HTTPS origin: CLI 0.2.3 validates only same-host wheel URLs. Do not replace this with an arbitrary third-party host or remove the SHA-256/version checks. The GitHub Release copy remains available as the canonical release asset.

## MCP Manager and model-light Workbench releases

- The Windows MCP Manager is released independently with tags `mcp-manager-vX.Y.Z`, using `.github/workflows/mcp-manager-release.yml`. It is a portable controller and requires the separately installed PokuAI CLI engine; it does not bundle Workbench or SmartCut dependencies.
- Workbench 0.1.5+ builds default to `POKUAI_BUNDLE_WHISPER_MODEL=0`, reducing installer size. Faster-Whisper downloads the selected model on first transcription and caches it. Set `POKUAI_BUNDLE_WHISPER_MODEL=1` only for offline/air-gapped bundles where the larger installer is intentional.
- Do not publish a manager download link until the matching `mcp-manager-vX.Y.Z` release and Windows executable have been published successfully.
