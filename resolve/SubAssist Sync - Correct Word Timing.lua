-- Local Resolve Free front end. All renders and edits target a project copy.
local manager, original, scratch
local windows = os.getenv("APPDATA") ~= nil
local root = windows and (os.getenv("APPDATA") .. "/SubAssist Sync")
    or (assert(os.getenv("HOME"), "HOME is unavailable") .. "/Library/Application Support/SubAssist Sync")
local stamp = os.date("%Y%m%d-%H%M%S") .. "-" .. tostring(bmd.createuuid()):gsub("%-", ""):lower():sub(1,8)
local marker = root .. "/queue/" .. stamp .. ".start.drp"
local stage, queued = "setup", false

-- Resolve Free's menu scripts have no file writer. Export a project marker
-- using the same supported API as the original worker handoff.
local function signal(label, project)
    return manager:ExportProject(project, root .. "/jobs/" .. stamp .. "-" .. label .. ".drp")
end

local function main()
    local app = rawget(_G, "resolve")
    if not app then error("Resolve scripting is unavailable") end
    manager = app:GetProjectManager()
    local source = manager:GetCurrentProject()
    local timeline = source and source:GetCurrentTimeline()
    assert(timeline, "Open the timeline you want to correct.")
    assert(not source:GetName():match("^SubAssist Sync audio "), "A correction is already running or the audio copy is open.")
    assert(not source:IsRenderingInProgress(), "Wait until the current render finishes.")
    local has_caption_track = false
    for i=1,timeline:GetTrackCount("video") do
        if timeline:GetTrackName("video", i) == "SubAssist" then
            has_caption_track = true
        end
    end
    assert(has_caption_track, "Send captions as one editable Text+ clip per caption from SubAssist first.")
    assert(bmd.fileexists(root .. "/installed.flag"), "The local SubAssist Sync worker is missing.")
    if windows then
        local function ready()
            local lease = math.floor(os.time()/10)
            return bmd.fileexists(root .. "/worker-ready-" .. lease .. ".flag") or
                   bmd.fileexists(root .. "/worker-ready-" .. (lease-1) .. ".flag")
        end
        local deadline = bmd.gettime() + 70
        while not ready() and bmd.gettime() < deadline do bmd.wait(.5) end
        assert(ready(), "The Windows worker is busy or could not start. Check " .. root .. "/Worker-service.log.")
    end
    local directory = root .. "/jobs/" .. stamp
    local snapshot = root .. "/jobs/" .. stamp .. "-source.drp"
    original = source:GetName()
    scratch = "SubAssist Sync audio " .. stamp
    local final = (windows and (original .. " - WhisperX ") or "WhisperX ") .. stamp
    local selected_index
    for i=1,source:GetTimelineCount() do
        local candidate = source:GetTimelineByIndex(i)
        if candidate and candidate:GetUniqueId() == timeline:GetUniqueId() then selected_index = i; break end
    end
    assert(selected_index, "Could not identify the active timeline.")
    assert(manager:ExportProject(original, snapshot), "Could not export a copy of the source project.")
    assert(bmd.fileexists(snapshot), "Resolve did not write the project export.")
    assert(manager:ExportProject(original, marker), "Could not start the local progress window.")
    queued = true
    stage = "audio"
    assert(manager:ImportProject(snapshot, scratch), "Could not create the audio-only working copy.")
    local copy = manager:LoadProject(scratch)
    assert(copy and copy:GetName() == scratch, "Could not open the audio-only working copy.")
    local copy_timeline = copy:GetTimelineByIndex(selected_index)
    assert(copy_timeline and copy:SetCurrentTimeline(copy_timeline), "Could not open the matching timeline.")
    app:OpenPage("deliver")
    assert(copy:SetCurrentRenderMode(1), "Could not select single-clip rendering.")
    local codecs = copy:GetRenderCodecs("wav") or {}
    local codec = codecs["Linear PCM"] or codecs["PCM"]
    if not codec then for _, value in pairs(codecs) do codec = value; break end end
    local extension = "wav"
    if not codec or not copy:SetCurrentRenderFormatAndCodec("wav", codec) then
        -- Resolve Free may expose audio-only export in its UI but not through Lua.
        -- Use a tiny black MP4 as an audio carrier on the scratch copy.
        extension = "mp4"
        assert(copy:SetCurrentRenderFormatAndCodec("mp4", "H264"), "Resolve could not select MP4 rendering.")
        for i=1,copy_timeline:GetTrackCount("video") do copy_timeline:SetTrackEnable("video", i, false) end
    end
    assert(copy:SetRenderSettings({SelectAllFrames=true, TargetDir=root .. "/jobs", CustomName=stamp .. "-audio",
                                   ExportVideo=extension=="mp4", ExportAudio=true, FormatWidth=480, FormatHeight=270,
                                   ResolutionWidth=480, ResolutionHeight=270, Quality=700}), "Could not set audio render options.")
    local render_job = assert(copy:AddRenderJob(), "Could not create the audio render job.")
    assert(copy:StartRendering(render_job), "Could not start rendering the audio copy.")
    bmd.wait(.25)
    local deadline = bmd.gettime() + 1800
    while copy:IsRenderingInProgress() and bmd.gettime() < deadline do bmd.wait(.25) end
    assert(not copy:IsRenderingInProgress(), "The audio copy is still rendering.")
    local status = copy:GetRenderJobStatus(render_job) or {}
    local result = tostring(status.JobStatus):lower()
    assert(not result:match("fail") and not result:match("cancel"),
           "The timeline audio render did not finish. " .. tostring(status.JobStatus))
    assert(bmd.fileexists(root .. "/jobs/" .. stamp .. "-audio." .. extension),
           "Audio render did not produce an audio file. " .. tostring(status.JobStatus))
    if not windows then
        copy:DeleteRenderJob(render_job)
        assert(app:OpenPage("edit"), "Could not leave Deliver after rendering.")
    end
    stage = "handoff"
    assert(signal("rendered", scratch), "Could not hand the job to the local worker.")
    deadline = bmd.gettime() + 1800
    while not bmd.fileexists(directory .. "/done.flag") do
        assert(not bmd.fileexists(directory .. "/failed.flag"), "Local alignment stopped. See " .. directory .. "/Error.txt")
        assert(bmd.gettime() < deadline, "The job is still running. Job folder: " .. directory)
        bmd.wait(.5)
    end
    local corrected = root .. "/Corrected Projects/WhisperX " .. stamp .. ".drp"
    assert(bmd.fileexists(corrected), "The worker did not publish a project.")
    stage = "opening"
    if windows then
        assert(manager:ImportProject(corrected, final), "The corrected export is ready to import: " .. corrected)
        local finished = manager:LoadProject(final)
        assert(finished and finished:GetName() == final, "The corrected project is in the Project Manager as " .. final)
        manager:DeleteProject(scratch)
        assert(app:OpenPage("edit") and app:GetCurrentPage() == "edit", "Could not switch to the Edit page.")
        assert(signal("opened", final), "The corrected project opened, but its completion status could not be written.")
    else
        -- Leave the scratch project's post-render context before invoking import.
        local current = manager:GetCurrentProject()
        if current and current:GetName() == scratch then
            assert(manager:LoadProject(original), "Could not exit the audio working copy.")
        end
        assert(app:OpenPage("edit"), "Could not open Edit before importing.")
        bmd.wait(.5)
        assert(manager:ImportProject(corrected, final), "Resolve rejected the corrected project. Export: " .. corrected)
        local finished = manager:LoadProject(final)
        assert(finished and finished:GetName() == final, "Could not open the imported project " .. final)
        local selected = finished:GetTimelineByIndex(selected_index)
        assert(selected and finished:SetCurrentTimeline(selected), "Could not open the corrected timeline.")
        assert(app:OpenPage("edit") and app:GetCurrentPage() == "edit", "Could not switch to the Edit page.")
        assert(signal("opened", final), "The corrected project opened, but its completion status could not be written.")
        manager:DeleteProject(scratch)
    end
    print("SubAssist Sync complete. Opened " .. final)
end

local ok, message = pcall(main)
if not ok then
    local explanation = tostring(message):gsub("^.-%.lua:%d+: ", ""):sub(1, windows and 52 or 70)
    local hex = explanation:gsub(".", function(c) return string.format("%02x", string.byte(c)) end)
    if manager then
        local current = manager:GetCurrentProject()
        if current then
            if not queued then pcall(manager.ExportProject, manager, current:GetName(), marker) end
            pcall(signal, "failed-" .. stage .. "-" .. hex, current:GetName())
        end
    end
    if manager and original and scratch then
        local current = manager:GetCurrentProject()
        if current and current:GetName() == scratch then pcall(manager.LoadProject, manager, original) end
    end
    local app = rawget(_G, "resolve")
    if not windows and app then pcall(app.OpenPage, app, "edit") end
    print("SubAssist Sync stopped: " .. tostring(message))
    local fusion_app = rawget(_G, "fusion") or rawget(_G, "fu")
    if windows and fusion_app and fusion_app.ShowConsole then pcall(fusion_app.ShowConsole, fusion_app) end
    error(message)
end
