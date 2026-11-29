# Combining the Windows changes with the workplace fix

This package is based only on the supplied subassist-sync-main.zip. The other
ChatGPT's changes were not available, so a conflict-free merge cannot be promised.
Keep its timing fixes: do not replace its whole repository with this ZIP.

## Small shared-code changes

Only two original executable files change:

- `src/worker.py`: read optional `SUBASSIST_SYNC_FFMPEG`; keep the original Mac
  bundle path as the fallback. Keep any workplace fixes to job processing.
- `resolve/SubAssist Sync - Correct Word Timing.lua`: choose APPDATA on Windows
  and HOME on Mac; require a recent Windows worker heartbeat before rendering;
  export queue markers to `*.pending.drp` and rename after export completes.
  Retain the workplace version's other render/timeline/timing fixes.

The atomic marker rename also applies on Mac. The queue worker already ignores
the pending filename; no queue-format migration is needed. If the workplace fix
changes job filenames, root locations or queue semantics, adapt both producers
and the Windows watcher before testing.

## Additive files

Add `installer/windows.py`, `src/windows_worker.py`, the four root CMD launchers,
`config/requirements-windows.lock`, both Windows test modules and these docs.
The Windows dependency file includes the original lock rather than replacing it.
No changes were made to `align_project.py`, `retime_subassist.py`, `manage.py`,
the AppleScript installer, VERSION, or the original dependency lock.
Documentation additions to README and MASTER_CONTEXT can be merged independently.

## Apply the accompanying patch

Start from a clean branch containing the workplace fix. Back up uncommitted work.
From its repository root, using the separately supplied windows-compatibility.patch:

```sh
git apply --check /path/to/windows-compatibility.patch
git apply /path/to/windows-compatibility.patch
```

If the check reports a conflict, do not force it or overwrite the workplace files.
Manually apply the small changes above to its versions, copy the new files, and
run the entire test suite. The patch uses the supplied ZIP as its baseline.
It has been checked for clean application to that exact baseline only.

Run the Windows checks in WINDOWS.md and then a real duplicate-project test.
Also rerun the original Mac smoke test because the shared Lua queue publication
changes. Preserve the workplace fix's release versioning rather than silently
rebranding this candidate as a verified v1.0.0 Windows release.
