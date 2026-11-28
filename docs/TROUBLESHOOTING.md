# Troubleshooting and recovery

| Symptom | What to do |
| --- | --- |
| macOS will not open a downloaded build | Use an approved Developer ID–signed and notarized build. Ask RidgewayX IT to sign and notarize the release under its Apple Developer account. |
| Installer asks for Python or SubAssist | Install official Python 3.12. Install SubAssist 0.1.8 in the publisher's standard per-user layout, then reopen the installer. |
| The Resolve command is missing | Close and reopen Resolve. Run **Check Installation**. Choose **Install or Repair** if it reports a missing script or registration. |
| The download or dependency check fails | Review `~/Library/Logs/SubAssist Sync Installer.log`. Reconnect to an approved network, then retry. A checksum mismatch stops installation. |
| Resolve stays on the temporary audio project | Let the render and alignment finish. Check **Workspace → Console** and `~/Library/Application Support/SubAssist Sync/Worker.log` for status. Job-level errors are recorded in the private jobs folder. |
| The style or track is unsupported | Open a project with the supported English 2D Text+ look, and use SubAssist's one-clip-per-caption output named **SubAssist**. Test changed styles or releases on a duplicate first. |
| The copy exists as a file but did not open | In Resolve choose **File → Import Project** and select the corrected DRP under `~/Library/Application Support/SubAssist Sync/Corrected Projects`. |

## Updates and rollback

1. Keep the verified v1.0.0 installer, source ZIP and release checksum. Back up corrected exports separately. Check for active jobs before changing versions.
2. Try any proposed new version on an isolated account and a duplicate edit. Use its release instructions after acceptance. The utility has no automatic updates.
3. To roll back, uninstall the newer menu integration using its installer, then install and diagnose the archived v1.0.0 build. Cached dependencies are reused only after checks. If Resolve or macOS was reinstalled, reinstall the supported vendor apps and Python first. Restore the known release and import your backed-up corrected exports.

Keep the machine-specific runtime backup private. A fresh install rebuilds the runtime for its new location. Python virtual environments carry machine-dependent interpreter and script references.
