@echo off
chcp 65001 >nul
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo 관리자 권한이 필요합니다. 허용 창이 뜨면 [예]를 눌러 주세요.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo.
echo  8000번 포트를 Tailscale 주소(100.64.x.x)에서만 열어 둡니다.
echo  학교·카페 와이파이나 공개 인터넷에서는 접속할 수 없습니다. (기숙사에서는 이 파일을 쓰세요)
echo.
netsh advfirewall firewall delete rule name="Geonis Stock Vibe 8000" >nul 2>&1
netsh advfirewall firewall delete rule name="Gone 8000" >nul 2>&1
netsh advfirewall firewall add rule name="Gone 8000" dir=in action=allow protocol=TCP localport=8000 profile=any remoteip=100.64.0.0/10
echo.
echo  완료되었습니다. 되돌리려면 "방화벽 닫기.bat"을 실행하세요.
echo.
pause
