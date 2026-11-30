# Master project context

## v1.2.4 Text+ position animations

The retimer now moves the existing Text+ position curves driven by a connected
XYPath alongside the opacity and size curves. It preserves curve values and
easing and still rejects unidentified animation controls. A saved export that
previously stopped at this check now verifies 672 editable words in 142 captions.
The macOS Workspace rerun reached the audio handoff. After restarting the same
installed worker against that job's saved render due to slow background
processing, Resolve automatically opened the resulting copy on Edit.

## v1.2.3 live alignment progress and batch-boundary retry

The worker publishes the number of aligned captions to each job folder as
WhisperX finishes batches. Both progress windows use the count to advance the
bar and show how long ago the count last changed. Resolve still confirms completion
after the editable copy opens on the Edit page.

When two independently aligned batches disagree on caption order, the worker
aligns the two adjacent captions against the same audio window. Caption text and
grouping are preserved. The existing timing validation still rejects unresolved overlaps.

Captions with a shared entrance keep their existing group animation and
follow the first spoken word. Verification reports which words share the group's
entrance. The macOS installer supports the original SubAssist 0.1.8 baseline
and the locally installed 0.1.9 build.

On Resolve Free 21.2.0 for macOS, the installed Workspace script rendered a
25-second duplicate, verified 50 editable words across 11 captions, and
automatically opened the corrected copy on Edit. Reprocessing the saved
16-minute failing export verified 3,087 editable words across 591 captions,
including a two-word shared entrance. Windows packaging and tests passed on
macOS. Native Windows verification remains pending.

## Windows compatibility candidate (2026-11-29)

Installer follow-up: Windows setup/diagnostics now saves per-attempt logs,
streams child-process errors into them, and retries transient asset-download
failures up to three attempts. Source comparison tolerates Git LF/CRLF conversion
but still detects content changes. Python 3.12.10 runtime diagnostics and model
loading passed locally. The initial two reported setup failures had no logs;
their original cause is unconfirmed. See the newer runtime verification below.

The Windows adaptation is additive: `installer/windows.py`, a locked polling
worker, CMD launchers, Windows dependency overlay and regression tests. Windows
uses `%APPDATA%/SubAssist Sync` and an explicitly configured/discovered FFmpeg.
Shared changes include the FFmpeg override, restricted-Lua Windows launch,
filename readiness leases and validated direct queue exports. A separate alignment
fix accounts for the selected timeline media origin when slicing rendered audio
and restores that origin in the output times. Retiming math and the Mac installer
are unchanged; overlap errors now identify the captions involved.
See [Windows setup and verification](docs/WINDOWS.md) for the tested boundaries
and [merge notes](docs/MERGE-WINDOWS.md) for integrating concurrent workplace fixes.
The Windows menu-to-worker-to-import workflow completed on a 35-caption test
copy (181 verified word onsets), after removing an extra caption with user
permission. Original project preserved; full visual/audio quality and native Mac
regression review remain outstanding. The historical baseline below describes
the original Mac project history, not new Windows validation.

Update this document with every significant change, including tested versions, dependencies, timing behavior, installation paths and recovery.

## Objective and history

SubAssist v0.1.8 already generated editable animated Text+ in Resolve Free. Word timings were visibly early or late. On PROMO, the difference was larger than fractional frame-rate rounding or the 1–2-frame entrance fade. SubAssist accepts subtitle cues, but an import that replaces timings inside existing caption groups was not established. The approved approach applies WhisperX timing after SubAssist bakes its existing curves.

A 20-second comparison was approved before full-length validation. v1.0.0 preserves the three installed Python modules and Resolve Lua menu script byte for byte. Packaging adds a graphical installer, version metadata, tests, and documentation around them.

## v1.2.2 Windows progress

The interactive Windows task launches a Tk progress window through the isolated environment's `pythonw.exe`. The shared Lua menu uses the same early job marker as macOS, while the Windows worker retains ZIP validation and supervised processing. The window reflects the job's stage files and Resolve's final opened or failed marker. The Windows installer checks that Tk is available. `config/windows-version` identifies this Windows package. The v1.2.1 macOS release remains available.

## v1.2.1 macOS import and progress fix

The production worker had successfully aligned and published the corrected archive. Resolve's log showed the script exited on `ProjectManager:ImportProject` while still in the post-render Deliver workflow. The same archive imported in a separate Edit-page probe. The patch removes the finished scratch render job, switches to Edit, leaves the scratch project before importing, and uses a bounded unique project name. Completion is emitted only after the imported project and its selected timeline are active on Edit.

Resolve Free 21.2 rejects Fusion UIManager and does not expose Lua file writes. The existing Resolve export handoff now starts the local worker and the non-activating AppKit progress panel before rendering. Resolve exports small project-lifecycle markers and the worker records alignment, synchronization and verification using job-local flags. A completed project or an actionable failure is visible in the panel. The macOS patch preserves the v1.2.0 Windows runtime and shared timeline-origin correction. The native progress panel is macOS-only.

## Architecture and decisions

- `resolve/` owns the Resolve workflow. It exports a saved snapshot, loads a temporary project copy, renders timeline audio in the temporary project, signals a private local queue, then imports and opens a corrected copy. Resolve Free exposed the H.264 render API in testing. The audio carrier is extracted to 16 kHz mono PCM using the installed SubAssist FFmpeg.
- `src/worker.py` handles the local queue and publishes a verified project export. The on-demand LaunchAgent stays registered for the current macOS user. Normal editing uses no manual Python or timing-file steps.
- `src/align_project.py` reads the active timeline's existing word layers, folds spoken numerals for alignment, and uses overlapping caption context with CPU English wav2vec2. Audio is processed locally.
- `src/retime_subassist.py` reads title and caption group data from Resolve project exports. It uses the true composition frame rate, moves baked size and opacity curves including handle times, and verifies each first half-opacity frame. The utility edits a new export, with the source project and media files left intact.
- `installer/` contains an AppleScript app front end and a per-user deployment backend. The installer chooses pinned dependencies and hash-checks downloaded acoustic and tokenizer data. Source and runtime constants live in `config/`.
- Worker and per-job logs live in the per-user application-support directory. `docs/` documents usage, recovery, licence boundaries, and verification. `tests/` contains synthetic regression coverage.

## Exact working baseline

| Component | Tested value |
| --- | --- |
| Platform | Apple silicon arm64, macOS 26.7.3 build 25G342 |
| Resolve | DaVinci Resolve Free 21.2.0 build 21.2.00006 |
| SubAssist | anukalp.wip SubAssist 0.1.8, publisher's per-user layout |
| Runtime | CPython 3.12.5; WhisperX 3.8.6; PyTorch and TorchAudio 2.8.0 |
| Alignment | TorchAudio WAV2VEC2_ASR_BASE_960H, NLTK punkt_tab, English on CPU |
| PROMO timebase | 24000/1001 fps |

The full dependency inventory is pinned in `config/requirements.lock`. Model and tokenizer SHA-256 values are in `config/dependencies.json`. The production files' SHA-256 values are in `docs/BASELINE-SHA256.txt`. A local backup contains the exact installed virtual environment, weights, tokenizer, source, and that machine's registration plist. Keep that backup with internal backups. It is deliberately excluded from distributed assets.

## Tests and limitations

[Verification record](docs/TEST_RESULTS.md) documents the approved PROMO outcome and installer checks. Test with an original-made or otherwise authorized fixture and compare XML/curve metadata and rendered playback independently. Avoid committing footage and project databases. Use isolated installer homes for maintenance tests.

Verified scope is English, one editable 2D Text+ layer per word within each caption clip, a single named SubAssist track on the active timeline, and PROMO's size/opacity animation family. Other styles, 3D, separate word tracks, languages, macOS builds, processors, and Resolve/SubAssist versions need validation before support claims. Export formats are Resolve implementation details and may change. Two incomplete PROMO fades were restored from a same-caption peer.

## Installation and recovery

macOS users should use the [v1.2.1 macOS patch](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.2.1). Windows users can use the [v1.2.2 Windows installer](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.2.2). The macOS package version is tracked in `config/macos-version`. The root `VERSION` is retained for the original v1.2.0 release automation.

Use the named [private v1.0.0 release](https://github.com/RidgewayX/subassist-sync/releases/tag/v1.0.0) and the [installation guide](docs/INSTALL.md). Preserve corrected project exports separately before a machine reset. Install the supported vendor apps and official Python 3.12 before running the installer. Use the same release installer to restore integration after a Resolve reinstall. Install updates manually after a duplicate-project smoke test. See [Troubleshooting and recovery](docs/TROUBLESHOOTING.md).

## Future maintenance

Developer ID signing and notarization are the remaining distribution gate. Use real-device testing before broadening supported looks or changing the Resolve export parser. A documented SubAssist word-timing handoff would remove the need for post-bake archive processing. Keep private release artifacts free of proprietary binaries, production media, personal locations, and credentials.
