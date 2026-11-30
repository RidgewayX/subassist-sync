# Windows 11 x64

See [merge notes](MERGE-WINDOWS.md) before combining workplace fixes.

## Install

1. Extract the entire ZIP to a permanent folder. Do not launch inside the ZIP.
2. Install **64-bit Python 3.12** from https://www.python.org/downloads/windows/,
   including the Windows `py` launcher. `py -3.12 --version` must work.
   Python 3.15 and Resolve's bundled Python are not substitutes for this runtime.
3. Install Resolve and SubAssist. The original project's tested baseline is
   Resolve 21.2 and SubAssist 0.1.8; other versions need a duplicate-project test.
4. Double-click `Install.cmd`. No administrator account is needed for the
   per-user plugin installation. Initial setup needs internet access and several
   GB of disk space for Python packages and model data.
5. FFmpeg is found from a saved setting, `SUBASSIST_SYNC_FFMPEG`, PATH, or
   `%LOCALAPPDATA%\Programs\anukalp.wip SubAssist\ffmpeg.exe`.
   For another installation layout, run in Command Prompt:

   ```bat
   Install.cmd "C:\path to SubAssist\ffmpeg.exe"
   ```

   To specify a custom Resolve location, use:

   ```bat
   py -3.12 installer\windows.py install --resolve "D:\Apps\Resolve\Resolve.exe" --ffmpeg "D:\Apps\SubAssist\ffmpeg.exe"
   ```

The installer creates `%APPDATA%\SubAssist Sync`, installs the unchanged pinned
dependencies plus Windows-only colorama 0.4.6, verifies asset SHA-256 hashes,
and loads the CPU alignment model before enabling the menu. It does not install
Python, Resolve, SubAssist, drivers, or a Windows service.

## Use

1. Restart Resolve after installation so it discovers the script.
2. Windows starts the worker at sign-in and retries within a minute if it exits.
   The worker runs without a console window. See
   `%APPDATA%\SubAssist Sync\Worker-service.log` for startup errors.
3. In Resolve, save a project with an active timeline containing the `SubAssist`
   video track and one editable Text+ clip per caption, as in the Mac workflow.
4. Choose Workspace > Scripts > SubAssist Sync - Correct Word Timing.
5. The script uses a temporary project for audio rendering and opens a corrected
   project copy. Verify that copy before continuing production editing.

This synchronizes the existing animated captions. It does not generate a new
transcript or change supported animation styles/languages. The existing scope
is English and the original size/opacity Text+ animation family.

## Diagnose, repair, remove

If setup fails, read the exact error above the final message. Every installer
or diagnostic attempt that reaches Python now saves a separate UTF-8 log under
`%APPDATA%\SubAssist Sync\setup-logs`. The terminal prints its full path. Keep
the failed attempt's log even if the next attempt succeeds; it contains package
installer output, the failed stage and traceback. Logs can include local paths;
review them before sharing. If Python 3.12 cannot launch, Install.cmd instead
shows the Python prerequisite directly before attempting any installation.

Model/tokenizer downloads retry transient connection failures, timeouts and
selected temporary HTTP errors up to three total attempts. Retries start the
download afresh. Permanent HTTP errors and SHA-256 failures still stop setup;
unverified bytes never replace the model. Package installation keeps pip's own
retry behavior. Diagnostics ignores LF/CRLF conversion in Python and Lua source
files, while still detecting actual content changes and checking model hashes.

Close the worker **while idle** before running `Diagnose.cmd`, `Install.cmd`
again, or `Uninstall.cmd`. A Windows file lock prevents concurrent workers and
installation while the worker is running. A stale lock file after a crash is
harmless; Windows releases the actual lock when the process exits.

`Diagnose.cmd` checks installed source, FFmpeg, dependencies, tokenizer, and
model loading. It does not prove rendered subtitle accuracy. If installation or
repair fails, fix the reported issue and rerun Install; the integration remains
disabled until setup succeeds. Repair is not a transactional runtime rollback.

Logs/errors: the worker console and `%APPDATA%\SubAssist Sync\jobs\<job>\Error.txt`.
Corrected projects: `%APPDATA%\SubAssist Sync\Corrected Projects`.
Uninstall disables the menu and worker but retains jobs, exports and dependencies.
An interrupted claimed job is retained, not automatically retried: inspect it,
return to the original saved project and submit a new correction.
Pending queue exports can also remain after an interrupted Resolve export;
inspect/archive these before rerunning installation if it reports queued jobs.

## Verification performed on 2026-11-29

Runtime follow-up: 29 automated tests passed on Python 3.12.10, including a
restricted-Lua harness without package/io/os.rename, incomplete and complete
queue exports, worker lease expiry, and zero/nonzero timeline origins.
The actual Windows Resolve menu rendered and handed audio to the worker.
This exposed a separate timeline-origin bug: DRP caption positions include the
01:00:00:00 origin, while the render begins at zero. Alignment now translates
between those coordinate systems without changing the retiming algorithm.
An extra final caption caused a protected overlap failure. With user permission,
that extra was removed only from a test copy; 35 captions / 181 word onsets
then passed alignment, transformation and archive verification. The installed
menu was rerun on that test copy: it rendered audio, published the corrected
project, imported it and opened it in Resolve successfully. Original project
was preserved. Full visual/audio quality review and native Mac regression
testing remain outstanding; this verifies this Windows workflow, not every look.

Installer follow-up: 23 automated tests passed with Python 3.12.10, including
interrupted downloads, bounded retries, preservation of the existing model,
retained subprocess failure output and line-ending comparisons. Diagnostics
also passed against the installed Windows runtime: pip check, tokenizer and
CPU English alignment model loading. The two initial user-reported installation
failures had no saved logs, so their exact cause remains unknown. No real
Resolve project correction was performed in this follow-up.

Initial compatibility verification (before the user's successful installation):

- All 16 automated tests passed on this Windows host using Python 3.15.2.
  Includes the five original timing tests, Windows FFmpeg configuration,
  real cross-process Windows locking, tokenizer extraction, and queue handling.
- Four tests executed the actual Lua menu with the installed Resolve Lua 5.1
  library and a simulated Resolve project API: Windows WAV, Windows MP4 fallback,
  missing-worker early exit, and retained Mac flow. These are not real renders.
- pip resolved the original dependency lock for `win_amd64`, CPython 3.12,
  with binary distributions; the extra Windows dependency was colorama 0.4.6.
- The installed Windows SubAssist FFmpeg executable successfully ran `-version`.
- Python 3.12 was absent, so installation/model loading and a real Resolve
  correction were not run. No live installation or user project was changed.
- Native macOS execution was not performed. Its installer and timing modules
  were preserved byte for byte; its Lua branch was exercised in the harness.

Before production use: install successfully; run Diagnose; correct a saved
20-second duplicate project; compare editable text, fonts, animation values,
caption timing and source-project preservation, then try a full timeline.

## Developer checks

From the extracted repository in PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
py -3.12 -B -m unittest discover -s tests -v
```

Lua tests use the default Resolve installation's `lua5.1.dll`; set
`SUBASSIST_TEST_LUA_DLL` for another location. They skip when the DLL is absent.
The Windows menu install path was checked against Resolve's local
`Support/Developer/Scripting/README.md`. Dependency metadata was checked against
PyPI, including https://pypi.org/project/whisperx/3.8.6/.


## v1.2.2 progress window

Extract the Windows installer ZIP and run **Install.cmd**. Install or repair Python 3.12 with **Tcl/Tk and IDLE** enabled if setup reports that Tk is missing. Restart Resolve and use **Workspace → Scripts → SubAssist Sync - Correct Word Timing**. A window follows the stages from audio extraction through opening the corrected timeline. Dismissing the window leaves the job running.

This patch was checked with Resolve's Lua 5.1 runtime and a simulated restricted Windows menu, plus Python tests for the desktop launcher and progress states. It still needs a smoke test on a physical Windows PC.
