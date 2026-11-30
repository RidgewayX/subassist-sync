### GitHub repository description

> A DaVinci Resolve companion for anukalp.wip’s SubAssist that uses WhisperX to sync animated captions to speech while keeping them editable as Text+.

### README intro

# SubAssist Sync

**SubAssist Sync corrects the timing of animated captions in DaVinci Resolve.** It’s a companion tool by for SubAssist, the original app created by anukalp.wip. SubAssist transcribes your timeline, lets you style and animate captions, and sends them to Resolve as editable Text+ clips. [Get the original SubAssist from anukalp.wip](https://anukalpwip.com/plugins/subassist/).

## How it works

1. **Create captions in SubAssist.** Style them, send them to Resolve as one editable Text+ clip per caption, and save your project.
2. **Run the timing correction.** Choose **Workspace → Scripts → SubAssist Sync - Correct Word Timing**. The script renders the active timeline’s audio, and a local WhisperX worker aligns the existing English caption words to the speech.
3. **Keep editing in the corrected copy.** SubAssist Sync adjusts when each word’s existing animation plays so its reveal lines up with the narration. Resolve opens a separate project copy with the caption text, styling, and animations still editable as Text+.

Alignment runs locally. Caption creation and styling happen in the original SubAssist app, which is installed separately.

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
