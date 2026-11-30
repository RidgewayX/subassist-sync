# SubAssist Sync

Internal RidgewayX utility that improves word timing in existing SubAssist Text+ captions using local WhisperX forced alignment. Resolve opens an editable corrected project copy.

## Releases

Use the [v1.2.1 macOS patch](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.2.1) for the automatic import fix and native progress panel. Use the [v1.2.2 Windows installer](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.2.2) for the Windows progress window.

## Install and use

**Windows 11 compatibility candidate:** see [Windows setup and validation](docs/WINDOWS.md).
For combining this with another active fix, see [merge notes](docs/MERGE-WINDOWS.md).
The original macOS installation instructions remain below.

Download the installer from the private release, then follow the [installation guide](docs/INSTALL.md). Save the timeline after sending SubAssist captions as one editable Text+ clip per caption. In Resolve choose **Workspace → Scripts → SubAssist Sync - Correct Word Timing**. Continue editing when the WhisperX project copy opens.

## Maintain

Read [MASTER_CONTEXT.md](MASTER_CONTEXT.md) before changes. Update it when behavior, supported environments, dependencies, or recovery steps change. See the [developer guide](docs/DEVELOPMENT.md), [troubleshooting](docs/TROUBLESHOOTING.md), [verification record](docs/TEST_RESULTS.md), and [dependency notices](docs/THIRD_PARTY.md).

This repository is for private RidgewayX use. RidgewayX has not granted a public software licence. Resolve, SubAssist, their artwork, project exports, and application bundles are excluded.

## Windows installer

[Download SubAssist Sync for Windows 11 x64](../../raw/refs/heads/main/downloads/SubAssist-Sync-Windows-x64-be2b71d.zip).
Extract the ZIP and double-click **Install.cmd**. Setup requires 64-bit Python
3.12 with the Windows Python launcher and configures the background worker.
See the [Windows setup guide](docs/WINDOWS.md) for prerequisites.
