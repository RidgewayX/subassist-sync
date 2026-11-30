-- Local Resolve Free front end. All renders and edits target a project copy.
local manager, original, scratch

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
    -- Resolve Free on Windows omits package, io, and os.rename from Lua.
    local windows = os.getenv("APPDATA") ~= nil
    local root
    if windows then
        root = assert(os.getenv("APPDATA"), "APPDATA is unavailable") .. "/SubAssist Sync"
    else
        root = assert(os.getenv("HOME"), "HOME is unavailable") .. "/Library/Application Support/SubAssist Sync"
    end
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
    local stamp = os.date("%Y%m%d-%H%M%S") .. "-" .. tostring(bmd.createuuid()):gsub("%-", ""):lower():sub(1,8)
    local directory = root .. "/jobs/" .. stamp
    local snapshot = root .. "/jobs/" .. stamp .. "-source.drp"
    original = source:GetName()
    scratch = "SubAssist Sync audio " .. stamp
    local final = original .. " - WhisperX " .. stamp
    local selected_index
    for i=1,source:GetTimelineCount() do
        local candidate = source:GetTimelineByIndex(i)
        if candidate and candidate:GetUniqueId() == timeline:GetUniqueId() then selected_index = i; break end
    end
    assert(selected_index, "Could not identify the active timeline.")
    assert(manager:ExportProject(original, snapshot), "Could not export a copy of the source project.")
    assert(bmd.fileexists(snapshot), "Resolve did not write the project export.")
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
    assert(bmd.fileexists(root .. "/jobs/" .. stamp .. "-audio." .. extension), "Audio render did not produce an audio file. " .. tostring(status.JobStatus))
    local marker = root .. "/queue/" .. stamp .. ".drp"
    if windows then
        -- Python validates the complete ZIP before claiming this direct export.
        assert(manager:ExportProject(scratch, marker), "Could not hand the job to the local worker.")
    else
        local pending = root .. "/queue/" .. stamp .. ".pending.drp"
        assert(manager:ExportProject(scratch, pending), "Could not hand the job to the local worker.")
        assert(os.rename(pending, marker), "Could not publish the local worker job.")
    end
    deadline = bmd.gettime() + 1800
    while not bmd.fileexists(directory .. "/done.flag") do
        assert(not bmd.fileexists(directory .. "/failed.flag"), "Local alignment stopped. See " .. directory .. "/Error.txt")
        assert(bmd.gettime() < deadline, "The job is still running. Job folder: " .. directory)
        bmd.wait(.5)
    end
    local corrected = root .. "/Corrected Projects/WhisperX " .. stamp .. ".drp"
    assert(bmd.fileexists(corrected), "The worker did not publish a project.")
    assert(manager:ImportProject(corrected, final), "The corrected export is ready to import: " .. corrected)
    local finished = manager:LoadProject(final)
    assert(finished and finished:GetName() == final, "The corrected project is in the Project Manager as " .. final)
    manager:DeleteProject(scratch)
    app:OpenPage("edit")
    print("SubAssist Sync complete. Opened " .. final)
end

local ok, message = pcall(main)
if not ok then
    if manager and original and scratch then
        local current = manager:GetCurrentProject()
        if current and current:GetName() == scratch then pcall(manager.LoadProject, manager, original) end
    end
    print("SubAssist Sync stopped: " .. tostring(message))
    local fusion_app = rawget(_G, "fusion") or rawget(_G, "fu")
    if fusion_app and fusion_app.ShowConsole then pcall(fusion_app.ShowConsole, fusion_app) end
    error(message)
end
