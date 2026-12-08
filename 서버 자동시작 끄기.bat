@echo off
chcp 65001 >nul
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'; $p = Join-Path $d 'Gone 서버.lnk'; $old = Join-Path $d 'Geoni Stock Vibe 서버.lnk'; if (Test-Path $old) { Remove-Item $old -Force }; if (Test-Path $p) { Remove-Item $p -Force; Write-Host '  자동시작을 껐어요. (지금 켜져 있는 서버는 그대로예요. 끄려면 서버 끄기.bat)' } else { Write-Host '  자동시작이 켜져 있지 않아요.' }"
echo.
pause
