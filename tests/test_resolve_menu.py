"""Execute the real menu in Lua 5.1 with a fake Resolve API and real queue files.

Set SUBASSIST_TEST_LUA_DLL to a Lua 5.1 library, or use the installed Windows Resolve DLL.
These tests do not connect to Resolve or modify any real projects.
"""
import ctypes
import json
import os
from pathlib import Path
import tempfile
import unittest

DLL = Path(os.environ.get("SUBASSIST_TEST_LUA_DLL", "C:/Program Files/Blackmagic Design/DaVinci Resolve/lua5.1.dll"))
MENU = Path(__file__).resolve().parents[1] / "resolve/SubAssist Sync - Correct Word Timing.lua"


@unittest.skipUnless(DLL.is_file(), "Requires a Lua 5.1 shared library")
class MenuTests(unittest.TestCase):
    def execute(self, windows, ready=True, mp4=False, restricted=False):
        with tempfile.TemporaryDirectory(prefix="SubAssist test ") as temporary:
            base = Path(temporary)
            root = base / ("SubAssist Sync" if windows else "Library/Application Support/SubAssist Sync")
            for folder in ("queue", "jobs", "Corrected Projects"):
                (root / folder).mkdir(parents=True)
            (root / "installed.flag").touch()
            code = r'''
local base, root, script, windows, ready, mp4 = BASE, ROOT, SCRIPT, WINDOWS, READY, MP4
local restricted = RESTRICTED
local open_file, run_file = io.open, dofile
package.config = windows and "\\\n;\n?\n!\n-\n" or "/\n;\n?\n!\n-\n"
os.getenv = function(key) if key == "HOME" or (windows and key == "APPDATA") then return base end end
local function write(path, data) local f=assert(open_file(path,"wb")); f:write(data or "test"); f:close() end
local function exists(path) local f=open_file(path,"rb"); if f then f:close(); return true end return false end
if ready then
    write(root .. "/worker.ready", tostring(os.time()))
    write(root .. "/worker-ready-" .. math.floor(os.time()/10) .. ".flag")
end
local stamp = os.date("%Y%m%d-%H%M%S") .. "-abcdef01"
local marker = root .. "/queue/" .. stamp .. ".drp"
local done = root .. "/jobs/" .. stamp .. "/done.flag"
-- Python creates this job directory before execution using a fixed os.date below.
os.date = function() return "20261129-123456" end
stamp = "20261129-123456-abcdef01"
marker = root .. "/queue/" .. stamp .. ".start.drp"
done = root .. "/jobs/" .. stamp .. "/done.flag"
local rendered, exported, imported, deleted = false, false, false, false
local timeline = {}
function timeline:GetTrackCount() return 1 end
function timeline:GetTrackName() return "SubAssist" end
function timeline:GetUniqueId() return "timeline" end
function timeline:SetTrackEnable(kind, index, enabled) assert(kind=="video" and not enabled); return true end
local current = "Original"
local project = {}
function project:GetName() return current end
function project:GetCurrentTimeline() return timeline end
function project:IsRenderingInProgress() return false end
function project:GetTimelineCount() return 1 end
function project:GetTimelineByIndex() return timeline end
function project:SetCurrentTimeline() return true end
function project:SetCurrentRenderMode() return true end
function project:GetRenderCodecs() return mp4 and {} or {PCM="pcm"} end
function project:SetCurrentRenderFormatAndCodec(format) assert(format==(mp4 and "mp4" or "wav")); return true end
local settings
function project:SetRenderSettings(value) settings=value; return true end
function project:AddRenderJob() return "job" end
function project:StartRendering()
    assert(current:match("^SubAssist Sync audio "))
    assert(settings.ExportAudio and settings.ExportVideo==mp4)
    assert(exists(marker), "Progress must be queued before rendering")
    write(settings.TargetDir .. "/" .. settings.CustomName .. (mp4 and ".mp4" or ".wav"))
    rendered=true; return true
end
function project:DeleteRenderJob() return true end
function project:GetRenderJobStatus() return {JobStatus="Complete"} end
local manager = {}
function manager:GetCurrentProject() return project end
function manager:ExportProject(name, path)
    if path:match("pending.drp$") or path==marker then assert(not exists(marker)); exported=true end
    write(path); return true
end
function manager:ImportProject(path, name)
    assert(exists(path))
    if name:match("WhisperX") then imported=true end
    return true
end
function manager:LoadProject(name) current=name; return project end
function manager:DeleteProject(name) assert(name:match("^SubAssist Sync audio ")); deleted=true; return true end
local page = "edit"
resolve = {GetProjectManager=function() return manager end, OpenPage=function(_, value) page=value; return true end, GetCurrentPage=function() return page end}
local clock = 0
bmd = {
    fileexists=exists,
    createuuid=function() return "abcdef01-0000-0000-0000-000000000000" end,
    gettime=function() return clock end,
    wait=function()
        clock = clock + .5
        if exists(marker) and exists(root .. "/jobs/" .. stamp .. "-rendered.drp") then
            assert(exported and rendered)
            write(root .. "/Corrected Projects/WhisperX " .. stamp .. ".drp")
            write(done)
        end
    end
}
local console_shown = false
fusion = {ShowConsole=function() console_shown=true end}
if restricted then package=nil; io=nil; os.rename=nil; dofile=nil; require=nil end
local ok, err = pcall(run_file, script)
if windows and not ready then
    assert(not ok and tostring(err):match("Worker%-service.log"), tostring(err))
    assert(not rendered and exported)
    assert(exists(marker), "Setup failure must start the progress panel")
    assert(console_shown, "Failure must show the console")
else
    assert(ok, tostring(err)); assert(imported and deleted)
    assert(current:match(windows and "^Original %- WhisperX " or "^WhisperX "))
    assert(page == "edit")
    assert(exists(root .. "/jobs/" .. stamp .. "-opened.drp"))
    assert(not exists(root .. "/queue/" .. stamp .. ".pending.drp"))
end
'''
            (root / "jobs/20261129-123456-abcdef01").mkdir()
            substitutions = {"BASE": json.dumps(base.as_posix()), "ROOT": json.dumps(root.as_posix()),
                             "SCRIPT": json.dumps(MENU.as_posix()), "WINDOWS": str(windows).lower(),
                             "READY": str(ready).lower(), "MP4": str(mp4).lower(),
                             "RESTRICTED": str(restricted).lower()}
            for name, value in substitutions.items():
                code = code.replace(name, value)
            dll = ctypes.CDLL(str(DLL))
            dll.luaL_newstate.restype = ctypes.c_void_p
            dll.luaL_openlibs.argtypes = [ctypes.c_void_p]
            dll.luaL_loadstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            dll.lua_pcall.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
            dll.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            dll.lua_tolstring.restype = ctypes.c_char_p
            dll.lua_close.argtypes = [ctypes.c_void_p]
            state = dll.luaL_newstate()
            try:
                dll.luaL_openlibs(state)
                result = dll.luaL_loadstring(state, code.encode("utf-8"))
                if result == 0:
                    result = dll.lua_pcall(state, 0, 0, 0)
                error = dll.lua_tolstring(state, -1, None) if result else b""
                self.assertEqual(result, 0, error.decode("utf-8", errors="replace"))
            finally:
                dll.lua_close(state)

    def test_windows_wav(self):
        self.execute(True)

    def test_windows_mp4_fallback(self):
        self.execute(True, mp4=True)

    def test_windows_no_worker_stops_before_render(self):
        self.execute(True, ready=False)

    def test_mac_flow_preserved(self):
        self.execute(False, ready=False)

    def test_windows_restricted_lua_without_package_io_or_rename(self):
        self.execute(True, restricted=True)
