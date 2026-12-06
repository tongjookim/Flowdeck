# Flow Deck PC Agent — Windows 자동 실행 등록
# 작업 스케줄러에 "로그온 시 실행 + 비정상 종료 시 자동 재시작" 으로 등록한다.
# 관리자 권한 불필요 (현재 사용자 전용 작업).

$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $dir 'run_agent_service.bat'
$name = 'FlowDeck PC Agent'
$user = "$env:USERDOMAIN\$env:USERNAME"

Write-Host '=== 기존 수동 에이전트 정리 ==='
Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'pc_agent' } |
    ForEach-Object {
        Write-Host ("  stop PID " + $_.ProcessId)
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }

Write-Host '=== 작업 스케줄러 등록 ==='
$action = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null

Write-Host '=== 지금 바로 시작 ==='
Start-ScheduledTask -TaskName $name
Start-Sleep -Seconds 4

Write-Host '=== 등록 결과 ==='
Get-ScheduledTask -TaskName $name | Select-Object TaskName, State, @{n='Triggers';e={$_.Triggers.Count}} | Format-List
Get-ScheduledTaskInfo -TaskName $name | Select-Object LastRunTime, LastTaskResult, NextRunTime | Format-List

Write-Host '=== 포트 확인 ==='
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, OwningProcess | Format-Table -AutoSize

Write-Host '=== ping ==='
try {
    (Invoke-RestMethod -Uri 'http://127.0.0.1:8765/ping' -TimeoutSec 5) | ConvertTo-Json -Compress
} catch {
    Write-Host ('FAIL: ' + $_.Exception.Message)
}

Write-Host ''
Write-Host "로그: $dir\agent.log"
Write-Host "해제: Unregister-ScheduledTask -TaskName '$name' -Confirm:`$false"
