param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$name = "SubAssist Sync Worker $($identity.User.Value)"
if ($Remove) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
    }
    return
}
$root = Join-Path $env:APPDATA 'SubAssist Sync'
$python = Join-Path $root 'venv\Scripts\pythonw.exe'
$worker = Join-Path $root 'windows_worker.py'
$action = New-ScheduledTaskAction -Execute $python -Argument ('-B "' + $worker + '" --background')
$logon = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$retry = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger @($logon, $retry) -Settings $settings -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $name
