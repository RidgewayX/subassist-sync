use scripting additions

on run
	set choices to {"Install or Repair", "Check Installation", "Uninstall"}
	set selected to choose from list choices with title "SubAssist Sync 1.0.0" with prompt "Choose what you want to do." default items {"Install or Repair"}
	if selected is false then return
	set actionName to "install"
	if item 1 of selected is "Check Installation" then set actionName to "diagnose"
	if item 1 of selected is "Uninstall" then
		display dialog "Remove the Resolve menu command and stop the local worker? Corrected projects and cached dependencies will be kept." buttons {"Cancel", "Uninstall"} default button "Cancel" cancel button "Cancel"
		set actionName to "uninstall"
	end if
	set pythonPath to "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12"
	try
		do shell script "/usr/bin/test -x " & quoted form of pythonPath
	on error
		set answer to display dialog "Install the signed Python 3.12 package from Python.org, then open this installer again." buttons {"Quit", "Open Python.org"} default button "Open Python.org" with icon caution
		if button returned of answer is "Open Python.org" then open location "https://www.python.org/downloads/macos/"
		return
	end try
	set resourceFolder to POSIX path of (path to resources)
	set logFolder to (POSIX path of (path to library folder from user domain)) & "Logs/"
	set logFile to logFolder & "SubAssist Sync Installer.log"
	set scriptPath to resourceFolder & "payload/installer/manage.py"
	try
		with timeout of 3600 seconds
			do shell script "/bin/mkdir -p " & quoted form of logFolder & " && " & quoted form of pythonPath & " -B " & quoted form of scriptPath & " " & quoted form of actionName & " > " & quoted form of logFile & " 2>&1"
		end timeout
		if actionName is "install" then
			display dialog "SubAssist Sync is ready. In Resolve, open Workspace → Scripts → SubAssist Sync - Correct Word Timing." buttons {"Done"} default button 1
		else if actionName is "diagnose" then
			display dialog "The installed menu, local worker, WhisperX and English alignment model passed their checks." buttons {"Done"} default button 1
		else
			display dialog "The menu item and local worker were removed. Corrected project files and cached dependencies were kept." buttons {"Done"} default button 1
		end if
	on error
		set errorLine to do shell script "/usr/bin/tail -n 8 " & quoted form of logFile
		display dialog "SubAssist Sync could not finish." & return & return & errorLine & return & return & "Full log: " & logFile buttons {"Done"} default button 1 with icon caution
	end try
end run
