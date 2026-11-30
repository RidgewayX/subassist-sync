# Install and use v1.2.1

## On another Mac

1. Install DaVinci Resolve Free 21.2 and anukalp.wip SubAssist 0.1.8 from their publishers. Use SubAssist's standard per-user installation. Install the official signed Python 3.12 package if it is missing. [Python macOS downloads](https://www.python.org/downloads/macos/)
2. Download the installer ZIP from the [private v1.2.1 release](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.2.1), verify its checksum against the release, then extract it. Open the approved Developer ID–signed and notarized build and choose **Install or Repair**. The installer prepares and checks its local runtime, downloads the pinned dependencies as needed, and registers the menu and worker for your account.
3. Open Resolve and confirm **Workspace → Scripts → SubAssist Sync - Correct Word Timing** is available. If Resolve was already open, reopen it once and check again.

The current private release contains an ad-hoc-signed build for internal review. It has no Developer ID signature or Apple notarization. For ordinary downloaded use on another Mac, RidgewayX needs a signed and notarized distribution build from its approved Apple Developer account. Keep Gatekeeper enabled. The installer does not request administrator privileges. The official system Python package may ask for administrator authorization when installed.

## Edit a project

Send the English captions from SubAssist as **one editable Text+ clip per caption**, leave its track named **SubAssist**, and save. Choose **Workspace → Scripts → SubAssist Sync - Correct Word Timing**. Follow the local progress window and wait for Resolve to open the project copy with **WhisperX** in its name, then continue editing there.

## Check, repair, or remove it

Open the approved installer and choose **Check Installation**, **Install or Repair**, or **Uninstall**. Uninstall removes the Resolve command and stops its per-user worker. It keeps corrected exports and the cached runtime for recovery. Check the [troubleshooting guide](TROUBLESHOOTING.md) before replacing vendor applications or switching versions.
