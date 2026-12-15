# Repository and release process

This document describes the prepared GitHub workflow. A public GitHub repository and a website-hosted update feed are separate parts of the delivery process.

## Repository

- Repository: https://github.com/pokujopo/pokuai
- Default branch: `main`
- Package: `pokuai-engine`
- Current tested baseline: `0.2.3`
- Version source of truth: `[project].version` in `pyproject.toml`

## Continuous integration

`.github/workflows/ci.yml` runs on pushes, pull requests, and manual dispatch. It checks the current Windows and Ubuntu targets using Python 3.13, installs FFmpeg, installs the package, checks dependencies, compiles Python modules, and runs CLI/doctor checks. macOS is intentionally excluded while native macOS testing is deferred.

The CI workflow is evidence from GitHub-hosted runners; it does not replace native testing of every supported computer and video codec.

## Creating a GitHub release

1. Complete tests and update `[project].version` in `pyproject.toml`.
2. Update the release notes and verify the source tree contains no secrets or user media.
3. Commit and push to `main`.
4. Create and push a matching version tag, for example `v0.2.4` only after the package version has been changed to `0.2.4`:

   ```bash
   git tag v0.2.4
   git push origin v0.2.4
   ```

5. The release workflow builds a wheel, computes SHA-256, generates `latest.json`, and creates a GitHub Release with the wheel, checksum file, and manifest attached.

Do not tag `v0.2.3` as a new release if that version is already the installed baseline. Do not publish a release until the source version and tag match.

## GitHub Pages update service and GitHub Releases

The current updater defaults to `https://pokujopo.github.io/pokuai/releases/latest.json`. Its validator requires:

- An HTTPS manifest URL.
- A stable `MAJOR.MINOR.PATCH` version.
- A wheel URL ending in `.whl`.
- The wheel URL hostname to match the manifest hostname.
- A valid 64-character SHA-256 digest.
- The downloaded wheel to be no larger than 50 MiB.

The GitHub workflow's manifest therefore points the wheel URL to `https://pokujopo.github.io/pokuai/releases/<wheel-file>`, not to a GitHub asset URL. After a GitHub release is created, a separate deployment step must upload the exact same wheel and generated `latest.json` to the website's `/releases/` directory. Verify that both URLs return over HTTPS and that the published wheel's SHA-256 matches the manifest. Until that is done, update notifications are not active for users.

## Repository safety checklist

Before every push/release:

- Confirm `.env` and all secrets are ignored.
- Confirm `.env.example` is present and contains placeholders only.
- Confirm `work/`, `outputs/`, source videos, generated MP4s, local caches, and backups are not staged.
- Confirm the packaged MediaPipe model file under `smartcut/models/` is included; it is required package data, not a disposable cache.
- Run CI-equivalent checks locally where possible.
- Verify the wheel contents include `smartcut` code, SVG templates, and the model data.
- Confirm the tag equals the version in `pyproject.toml`.

## Current release status

The GitHub Pages workflow deploys the website and update manifest from the repository. The release workflow publishes the matching wheel and checksum when an official version tag is pushed. Review CI results before publishing a release.

## GitHub Pages website and update manifest

The official static website is published from this repository with GitHub Pages:

- Website: https://pokujopo.github.io/pokuai/
- Update manifest: https://pokujopo.github.io/pokuai/releases/latest.json
- Release wheel: an asset attached to the matching `pokujopo/pokuai` GitHub Release.

In the repository, open **Settings → Pages → Build and deployment** and set **Source** to **GitHub Actions**. The `Deploy PokuAI GitHub Pages` workflow publishes the website on pushes to `main`. After a successful `Build PokuAI GitHub Release` workflow, it downloads that release's `latest.json` asset and deploys it to the `releases/` directory.

The updater accepts an HTTPS wheel hosted on the manifest's domain or the official asset path `github.com/pokujopo/pokuai/releases/download/v<VERSION>/...whl`. It verifies SHA-256 before installation. No VPS or external web server is required.
