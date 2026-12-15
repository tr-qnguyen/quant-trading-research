# Registers three Windows Task Scheduler tasks (current user, no admin needed): the derivatives collector and the board.
#   QuantTrading-DerivsWS    liquidation stream: starts at logon and is re-launched every 15 min if not running
#                            (a second copy exits at once: single-instance lock). Never time-limited.
#   QuantTrading-DerivsSync  REST sync (open interest, funding, fundingInfo): daily 07:30 local (00:30 UTC) and at
#                            logon; a missed run (computer asleep/off) starts as soon as possible.
#   QuantTrading-Board       rebuilds research/live/board/latest_*.html every 15 min (python -m lab.live.board --auto,
#                            about 0.2 MB of raw API responses per run). Open pages reload themselves.
# Limits: tasks run only while this user is logged on. Sleep, shutdown or no network stop liquidation collection;
# events in that time are lost for good. Open interest is recoverable only if a sync runs within 30 days.
# Usage:  powershell -ExecutionPolicy Bypass -File lab\live\install_derivs_tasks.ps1          (install / update)
#         powershell -ExecutionPolicy Bypass -File lab\live\install_derivs_tasks.ps1 -Remove  (uninstall)
param([switch]$Remove)
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$py = Join-Path $repo ".venv\Scripts\pythonw.exe"
$names = "QuantTrading-DerivsWS", "QuantTrading-DerivsSync", "QuantTrading-Board"
foreach ($n in $names) { Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue }
if ($Remove) { Write-Output "removed: $($names -join ', ')"; return }

$user = "$env:USERDOMAIN\$env:USERNAME"
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user

$wsAction = New-ScheduledTaskAction -Execute $py -Argument "-m lab.data.derivs_collector ws" -WorkingDirectory $repo
$every15 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$wsSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $names[0] -Action $wsAction -Trigger $logon, $every15 -Settings $wsSettings `
    -Description "Binance liquidation snapshot stream (incomplete by design: max 1 event/symbol/second)" | Out-Null

$syncAction = New-ScheduledTaskAction -Execute $py -Argument "-m lab.data.derivs_collector sync" -WorkingDirectory $repo
$daily = New-ScheduledTaskTrigger -Daily -At "07:30"
$syncSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $names[1] -Action $syncAction -Trigger $logon, $daily -Settings $syncSettings `
    -Description "Binance open interest / funding / fundingInfo daily sync" | Out-Null

$boardAction = New-ScheduledTaskAction -Execute $py -Argument "-m lab.live.board --auto" -WorkingDirectory $repo
$board15 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$boardSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $names[2] -Action $boardAction -Trigger $logon, $board15 -Settings $boardSettings `
    -Description "Market State Board refresh every 15 minutes" | Out-Null

Start-ScheduledTask -TaskName $names[0]
Get-ScheduledTask -TaskName $names | Select-Object TaskName, State
