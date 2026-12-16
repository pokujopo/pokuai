# Repository and release process

This document describes the GitHub-based build, website, and update delivery process. The static website and the update feed are published through GitHub Pages; package wheels are distributed through GitHub Releases. A VPS or external web server is not required.

## Repository and versioning

- Repository: https://github.com/pokujopo/pokuai
- Default branch: `main`
- Package: `pokuai-engine`
- Version source of truth: `[project].version` in `pyproject.toml`
- Current source checkout version: `0.2.4` (this can be ahead of the latest published release)

The source version, Git tag, and published release must match for every new release. A version number in a local checkout does not mean that version has already been published.

## Continuous integration

`.github/workflows/ci.yml` runs on pushes, pull requests, and manual dispatch. It checks the Ubuntu and Windows targets using the configured Python matrix, installs FFmpeg, installs the package, checks dependencies, compiles Python modules, and runs CLI/doctor checks.

CI evidence from GitHub-hosted runners does not replace native testing of every supported computer, CPU, codec, or video. For a SmartCut framing change, also test a real local video with the intended framing flag and inspect the rendered output.

## SmartCut feature verification before release

Before tagging a release that includes framing changes:

```bash
git diff --check
.venv/bin/python -m compileall -q smartcut
pokuai smartcut --help
```

Run a local Face Tracking sample:

```bash
pokuai smartcut /path/to/video.mp4 --facetrace --aspect-ratio 9:16 --max-clips 1
```

Run a separate blurred-background sample:

```bash
pokuai smartcut /path/to/video.mp4 --blur --aspect-ratio 9:16 --max-clips 1
```

Inspect the output video and the job manifest. Confirm that the manifest records the selected `framing_style`, and never commit the source video, generated clips, workspace, or logs containing private data.

## Creating a GitHub release

1. Complete local tests and update `[project].version` in `pyproject.toml`.
2. Update release notes and verify the source tree contains no secrets or user media.
3. Commit and push the release source to `main`.
4. Create and push a matching version tag. Replace the example with the actual version in `pyproject.toml`:

   ```bash
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```

5. The release workflow builds the wheel, verifies package metadata, computes `SHA256SUMS.txt`, and creates the corresponding GitHub Release with the distribution artifacts.
6. Review the GitHub Actions result and verify that the release contains the wheel and checksum file.

Do not push a tag until the package version, source commit, and intended release notes are correct. Do not reuse an already-published tag as a new release.

## GitHub Pages website and update manifest

The official static website is published from the repository with GitHub Pages:

- Website: https://pokujopo.github.io/pokuai/
- Update manifest: https://pokujopo.github.io/pokuai/releases/latest.json
- Package wheel: an asset attached to the matching `pokujopo/pokuai` GitHub Release.

In repository **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**. The Pages workflow builds the static site from `site/` and deploys it on pushes to `main`.

The Pages workflow also obtains the latest eligible GitHub Release wheel and checksum, verifies the wheel checksum and package metadata, and generates `releases/latest.json` for the Pages site. The manifest points to the corresponding official GitHub Release asset URL, not to a VPS and not to an unverified local wheel. The Pages deployment therefore keeps the update manifest and the published release artifact linked to the same package build.

The updater defaults to the Pages manifest URL and validates HTTPS, version metadata, the allowed official wheel URL, the `.whl` filename, and SHA-256 before installation. No VPS or external web server is part of this release path.

After a successful Pages deployment, verify:

```bash
curl -fsS https://pokujopo.github.io/pokuai/
curl -fsS https://pokujopo.github.io/pokuai/releases/latest.json
```

Then verify the manifest's version, GitHub Release wheel URL, and SHA-256 against the actual downloaded release asset. Do not announce an update as available until the manifest and wheel have both been verified.

## Website source files

The editable website files are:

| Path | Purpose |
|---|---|
| `site/index.html` | Main landing page |
| `site/assets/css/pokuai.css` | Website styles and responsive layout |
| `site/releases/index.html` | Releases page |
| `site/assets/brand/pokuai-mark.svg` | PokuAI brand mark |
| `site/favicon.svg` | Browser tab icon |

Edit these source files and push to `main`; the GitHub Pages workflow publishes the changes. Documentation diagrams are under `docs/assets/`. Video design templates are separate files under `smartcut/assets/templates/` and are not website assets.

## Repository safety checklist

Before every push/release:

- Confirm `.env` and all secrets are ignored.
- Confirm `.env.example` is present and contains placeholders only.
- Confirm `work/`, `outputs/`, source videos, generated MP4s, local caches, build directories, and backups are not staged.
- Confirm the packaged MediaPipe model file under `smartcut/models/` is included; it is required package data, not a disposable cache.
- Run CI-equivalent checks locally where possible.
- Verify wheel contents include `smartcut` code, SVG templates, and model data.
- Confirm the tag equals the version in `pyproject.toml`.
- Confirm `git diff --check` is clean and inspect `git status --short` before committing.

## Current release status

The development documentation describes the current source tree. It does not create a Git tag or publish a release. The next public update becomes available only after the matching GitHub Release and GitHub Pages manifest have been built and deployed successfully. Check the repository's Releases page and Actions runs for the authoritative published state.
