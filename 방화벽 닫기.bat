@echo off
chcp 65001 >nul
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo 관리자 권한이 필요합니다. 허용 창이 뜨면 [예]를 눌러 주세요.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo.
netsh advfirewall firewall delete rule name="Geonis Stock Vibe 8000" >nul 2>&1
netsh advfirewall firewall delete rule name="Gone 8000"
echo.
echo  8000번 포트를 닫았습니다. (이 PC 안에서 쓰는 http://localhost:8000 은 그대로 됩니다)
echo.
pause
