SubAssist Sync now supports Windows 11 x64 for correcting editable SubAssist captions in DaVinci Resolve.

### What’s new

- Per-user Windows installer with setup logs and dependency checks.
- Background worker starts at sign-in and restarts automatically if it exits.
- Windows Resolve menu support and corrected alignment for timelines with a nonzero start timecode.

### Install on Windows

Download the Windows x64 installer ZIP under **Assets**, extract it, and run **Install.cmd**. Setup requires 64-bit Python 3.12 with the Windows Python launcher, DaVinci Resolve, and SubAssist or a configured FFmpeg executable.

After setup, restart Resolve and choose **Workspace → Scripts → SubAssist Sync – Correct Word Timing**. The script opens a corrected project copy.

The Windows workflow was tested in Resolve on a project copy with 35 captions and 181 word onsets. The original macOS installer remains available on the [v1.0.0 release page](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.0.0).
