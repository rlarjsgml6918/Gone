@echo off
chcp 65001 >nul
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo 관리자 권한이 필요합니다. 허용 창이 뜨면 [예]를 눌러 주세요.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo.
echo  [주의] 집 와이파이 같은 내부망에서도 접속할 수 있게 8000번 포트를 엽니다.
echo  집에서만 쓰세요. 기숙사·학교·카페 와이파이에서는 "방화벽 열기.bat"(Tailscale 전용)을 쓰세요.
echo.
choice /c YN /m "정말 집 와이파이까지 여시겠습니까"
if errorlevel 2 exit /b
netsh advfirewall firewall delete rule name="Geonis Stock Vibe 8000" >nul 2>&1
netsh advfirewall firewall delete rule name="Gone 8000" >nul 2>&1
netsh advfirewall firewall add rule name="Gone 8000" dir=in action=allow protocol=TCP localport=8000 profile=any remoteip=192.168.0.0/16,10.0.0.0/8,172.16.0.0/12,100.64.0.0/10
echo.
echo  완료되었습니다. 되돌리려면 "방화벽 닫기.bat"을 실행하세요.
echo.
pause
