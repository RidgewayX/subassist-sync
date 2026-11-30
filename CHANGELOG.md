# Changelog

## 1.2.4

- Preserve connected Text+ word-position animations and move their keyframes with the other word controls.

## 1.2.3 · 2026-11-30

- Show the live caption count and time since the last alignment update on macOS and Windows.
- Retry conflicting WhisperX batch boundaries with both adjacent captions in one audio window.
- Preserve captions whose words were designed to appear together and sync the group to its first spoken word.

## 1.2.2 · 2026-11-30

- Added a Windows progress window for Resolve audio extraction, WhisperX alignment, caption synchronization, project creation and opening.
- Added completion and failure reporting and a Tk prerequisite check to Windows setup.

## 1.2.1 · 2026-11-30

- Return to Edit and leave the scratch project before importing the corrected export.
- Show audio extraction, local alignment, caption synchronization, project creation, and opening progress in a local window.
- Display stage-specific failures and log details. Confirm the corrected project and its timeline are open before reporting completion.
- Package the progress app in the graphical installer and support upgrading v1.0.0.

## 1.2.0

- Windows 11 support and rendered-audio timeline-origin correction.

## 1.0.0 · 2026-11-28

- Preserved the validated Resolve Lua and WhisperX timing implementation.
- Added per-user graphical installation, diagnostic checks, repair, and non-destructive removal of the integration.
- Locked the working Python dependency set and recorded checksums for the alignment model, tokenizer, and production code.
- Added verification tests and internal maintenance, recovery and distribution guides.
- Documented the need for Developer ID signing and notarization before ordinary downloaded installation.
