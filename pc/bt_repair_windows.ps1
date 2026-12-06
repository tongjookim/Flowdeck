# Flow Deck - Windows Bluetooth HID pairing repair helper
# Run: powershell -ExecutionPolicy Bypass -File .\bt_repair_windows.ps1
# No admin rights required.

Write-Host '==========================================================' -ForegroundColor Cyan
Write-Host ' Flow Deck - Bluetooth HID pairing repair' -ForegroundColor Cyan
Write-Host '==========================================================' -ForegroundColor Cyan
Write-Host ''
Write-Host 'Symptom : app selects the PC, then disconnects after ~15s.' -ForegroundColor Yellow
Write-Host 'Cause   : Windows paired the tablet as an AUDIO (AVRCP) device only.' -ForegroundColor Yellow
Write-Host '          The HID keyboard service (L2CAP PSM 0x0011/0x0013) is not' -ForegroundColor Yellow
Write-Host '          exposed for this pairing -> L2CAP reject reason 0x0002.' -ForegroundColor Yellow
Write-Host '          Android HID registration is OK; the Windows pairing cache is stale.' -ForegroundColor Yellow
Write-Host ''
Write-Host '[STEPS]' -ForegroundColor Green
Write-Host ' 1. In the Bluetooth settings window that opens now,' -ForegroundColor White
Write-Host "    select 'Samsung Galaxy Note Pro 12.2' -> Remove device" -ForegroundColor White
Write-Host ' 2. Keep the Flow Deck app OPEN on the tablet (HID app must be registered).' -ForegroundColor White
Write-Host ' 3. On Windows: Add device -> Bluetooth -> choose the tablet -> pair.' -ForegroundColor White
Write-Host '    It must now appear as a KEYBOARD, not only as audio.' -ForegroundColor White
Write-Host ' 4. If Windows shows a "connect keyboard" notification, click Allow/Connect.' -ForegroundColor White
Write-Host ' 5. Back in the app: Settings -> Reconnect (or select the PC again).' -ForegroundColor White
Write-Host ''
Write-Host ' Optional: also forget DESKTOP-4MAAPNB on the tablet, then re-pair from Windows.' -ForegroundColor Gray
Write-Host ' Fallback: use the Wi-Fi agent instead - it is already working.' -ForegroundColor Gray
Write-Host ''

Write-Host 'Opening Windows Bluetooth settings...' -ForegroundColor Cyan
try {
    Start-Process 'ms-settings:bluetooth' | Out-Null
    Write-Host 'Opened.' -ForegroundColor Green
} catch {
    Write-Host ('Open manually: Win+I -> Bluetooth & devices  (' + $_.Exception.Message + ')') -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'Bluetooth devices currently registered for this tablet on Windows:' -ForegroundColor Cyan
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'A87C01E1DB69' -or $_.FriendlyName -match 'Galaxy Note Pro' } |
    Select-Object Status, FriendlyName | Format-Table -AutoSize
