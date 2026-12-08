@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  윈도우에 로그인할 때마다 서버가 창 없이 뒤에서 자동으로 켜지게 합니다.
echo  (Tailscale 전용 모드로 켜져요. 이 PC에서는 http://localhost:8000 으로 열면 됩니다)
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\Gone 서버.lnk'; $old = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\Geoni Stock Vibe 서버.lnk'; if (Test-Path $old) { Remove-Item $old -Force }; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($p); $s.TargetPath = 'powershell.exe'; $s.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File \"%~dp0서버 백그라운드 실행.ps1\"'; $s.WorkingDirectory = '%~dp0'; $s.WindowStyle = 7; $s.Save(); Write-Host ('  등록했어요: ' + $p)"
echo.
echo  지금 바로 한 번 켤까요? (다음 로그인부터는 자동으로 켜져요)
choice /c YN /m " 지금 켜기"
if errorlevel 2 goto end
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0서버 백그라운드 실행.ps1"
echo  서버를 켰어요. 몇 초 뒤에 폰이나 http://localhost:8000 으로 열어 보세요.
:end
echo.
echo  [꼭 확인] 폰에서 쓰려면 "방화벽 열기.bat"을 한 번 실행했는지, Tailscale이 켜져 있는지 확인하세요.
echo  끄려면 "서버 자동시작 끄기.bat" 또는 "서버 끄기.bat"을 실행하세요.
echo.
pause
