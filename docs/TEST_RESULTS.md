# Verification record

## Approved full PROMO baseline

Recorded on an Apple silicon Mac with macOS 26.7.3, Resolve Free 21.2.0 and SubAssist 0.1.8. Resolve rendered 7,745 video frames at 24000/1001 fps, about 5:23. The corrected project contained 672 editable words in 142 original caption groups. Imported word-opacity frames matched the aligned targets. Fonts, text, colours, placement, grouping and baked curve values were checked. Two incomplete fades were restored using a same-caption peer. The source project database matched its original checksum.

| Measure | Result |
| --- | --- |
| Original mean error across 13 waveform checkpoints | 275 ms |
| Corrected mean error across the same checkpoints | 46 ms |
| Corrected checkpoints within two frames | 11 of 13 |

The installed v1.0.0 core was tested through the real Resolve Workspace command, including duplicate creation, scratch audio render, WhisperX alignment, corrected-project generation and automatic import. A short regression run ran the completed menu command without intervention.

## Installer and distribution checks

- Five automated source regression tests cover fractional frame placement, animation key and handle translation, entrance lead-ins, composition encoding and spoken numbers.
- A fresh isolated per-user directory downloaded the pinned dependencies and checksum-verified resources. Python dependency checks, tokenizer use and model loading passed.
- The worker from that fresh installation processed an authorized short fixture into a new verified Resolve archive with 50 editable words across 11 groups.
- Reused-runtime installation, dependency detection, removal and restoration were tested in a separate per-user directory. The isolated mode writes menu and worker files but skips live LaunchAgent registration.
- The graphical app compiles, its ad-hoc signature verifies, and its ZIP passes archive validation. Default Gatekeeper assessment rejects the ad-hoc build. Developer ID signing, Apple notarization, downloaded GUI installation on another physical Mac, and production-path installation/uninstall by this app were not verified.

The currently working production installation was preserved byte for byte. Production audio, footage, timing reports, Resolve databases, and the local machine runtime archive are excluded from the repository and release assets.
